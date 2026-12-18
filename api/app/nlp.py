"""Analyse NLP avec Hugging Face : sentiment et détection de thèmes."""
import logging
from functools import lru_cache

from transformers import pipeline

from .config import get_settings

logger = logging.getLogger(__name__)

# Thèmes candidats. Clé = libellé stocké en base (français) ;
# valeur = description envoyée au modèle, en anglais car c'est la langue
# d'entraînement du modèle NLI. Plus la description est précise, meilleur
# est le zero-shot.
THEMES: dict[str, str] = {
    "solitude": "loneliness and social isolation",
    "soutien_psychologique": "seeking or offering emotional support or therapy",
    "symptomes": "symptoms of depression such as sadness, fatigue, insomnia or loss of interest",
    "idees_suicidaires": "suicidal thoughts or self-harm",
    "traitement_medicaments": "medication, antidepressants or medical treatment",
    "guerison_espoir": "recovery, hope and feeling better",
    "sensibilisation": "mental health awareness and fighting stigma",
}
# Phrase "hypothèse" testée par le modèle NLI pour chaque thème :
# le texte implique-t-il "This text is about loneliness and social isolation." ?
HYPOTHESIS_TEMPLATE = "This text is about {}."

# Dictionnaire inverse : description anglaise -> libellé français
_DESCRIPTION_TO_THEME = {v: k for k, v in THEMES.items()}


# lru_cache : chaque modèle n'est chargé qu'UNE fois en mémoire, puis réutilisé
@lru_cache
def get_sentiment_pipeline():
    model = get_settings().sentiment_model
    logger.info("Chargement du modèle de sentiment %s", model)
    return pipeline("sentiment-analysis", model=model, device=-1)  # -1 = CPU


@lru_cache
def get_theme_pipeline():
    model = get_settings().theme_model
    logger.info("Chargement du modèle de thèmes %s", model)
    return pipeline("zero-shot-classification", model=model, device=-1)


def load_models() -> None:
    """Précharge les deux modèles (appelé au démarrage de l'API)."""
    get_sentiment_pipeline()
    get_theme_pipeline()


def analyze_sentiment(texts: list[str]) -> list[dict]:
    """Renvoie {label, score} pour chaque texte."""
    results = get_sentiment_pipeline()(
        texts,
        batch_size=get_settings().batch_size,
        truncation=True,   # les textes trop longs sont coupés...
        max_length=512,    # ...à la taille max acceptée par RoBERTa
    )
    return [{"label": r["label"].lower(), "score": round(float(r["score"]), 4)} for r in results]


def detect_themes(texts: list[str]) -> list[list[dict]]:
    """Renvoie, pour chaque texte, la liste des thèmes au-dessus du seuil."""
    settings = get_settings()
    results = get_theme_pipeline()(
        texts,
        candidate_labels=list(THEMES.values()),
        hypothesis_template=HYPOTHESIS_TEMPLATE,
        multi_label=True,  # chaque thème est évalué indépendamment (scores entre 0 et 1)
        batch_size=settings.batch_size,
    )
    if isinstance(results, dict):  # avec un seul texte, le pipeline renvoie un dict
        results = [results]

    all_themes = []
    for r in results:
        # Le pipeline renvoie les labels déjà triés par score décroissant
        themes = [
            {"label": _DESCRIPTION_TO_THEME[label], "score": round(float(score), 4)}
            for label, score in zip(r["labels"], r["scores"])
            if score >= settings.theme_threshold
        ]
        all_themes.append(themes)
    return all_themes


def analyze(texts: list[str]) -> list[dict]:
    """Sentiment + thèmes pour une liste de textes DÉJÀ nettoyés."""
    if not texts:
        return []
    # Un texte vide (ex. un post composé uniquement d'emojis) ferait échouer le modèle
    safe_texts = [t if t.strip() else "empty" for t in texts]
    sentiments = analyze_sentiment(safe_texts)
    themes = detect_themes(safe_texts)
    return [
        {
            "sentiment": s,
            "themes": t,
            "dominant_theme": t[0]["label"] if t else None,  # thème au score le plus élevé
        }
        for s, t in zip(sentiments, themes)
    ]