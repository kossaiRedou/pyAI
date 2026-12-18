"""Schémas Pydantic : format des requêtes et des réponses de l'API."""
from pydantic import BaseModel, Field
from datetime import datetime

class TextsRequest(BaseModel):
    """Corps de requête : une liste de textes à traiter."""
    # min_length=1 : on refuse une liste vide
    # max_length=256 : on limite la taille d'un lot pour protéger l'API (mémoire, temps)
    texts: list[str] = Field(..., min_length=1, max_length=256)


class CleanedText(BaseModel):
    """Résultat du nettoyage d'un texte."""
    original: str          # texte brut reçu
    clean_text: str        # pour les modèles NLP (casse et ponctuation conservées)
    normalized_text: str   # forme canonique (recherche, stats)
    hashtags: list[str]    # hashtags extraits avant nettoyage
    
    

# ==============================
# pour la partie NLP
#===============================
class Sentiment(BaseModel):
    label: str    # positive / neutral / negative
    score: float  # confiance du modèle (0 à 1)


class Theme(BaseModel):
    label: str    # ex. "solitude"
    score: float


class AnalyzedText(CleanedText):
    """Hérite de CleanedText : on garde le nettoyage et on ajoute l'analyse."""
    sentiment: Sentiment
    themes: list[Theme]
    dominant_theme: str | None
    
    


# ==============================
# pour le stockage (pipeline scraper -> API -> MongoDB)
# ==============================
class RawPost(BaseModel):
    """Un post tel qu'il arrive du scraper."""
    post_id: str                       # identifiant du post sur la plateforme
    source: str                        # "twitter", "facebook", "sample"...
    text: str
    author_id: str | None = None       # identifiant de l'auteur sur la plateforme
    lang: str | None = None
    created_at: datetime | None = None
    url: str | None = None
    metrics: dict = Field(default_factory=dict)  # likes, retweets...


class ProcessRequest(BaseModel):
    posts: list[RawPost] = Field(..., min_length=1, max_length=256)


class ProcessResponse(BaseModel):
    received: int   # posts reçus
    inserted: int   # nouveaux posts analysés et enregistrés
    skipped: int    # posts déjà présents en base (ou en double dans le lot) : écartés