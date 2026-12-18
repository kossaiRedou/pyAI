"""API FastAPI : nettoyage  analyse NLP) des posts #Depression."""
import logging

from fastapi import FastAPI

from .cleaning import clean_text, extract_hashtags, normalize_text #fonction dejà declarées
from .schemas import CleanedText, TextsRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("api")


# declaration de l'appli
app = FastAPI(
    title="Depression posts analysis API",
    description="Nettoyage, analyse de sentiment et détection de thèmes de posts #Depression.",
    version="1.0.0",
)

#===============================================
# nettoyage
#=============================================

def _clean(text: str) -> CleanedText:
    """Applique les fonctions de cleaning.py à un texte."""
    return CleanedText(
        original=text,
        clean_text=clean_text(text),
        normalized_text=normalize_text(text),
        hashtags=extract_hashtags(text),
    )


@app.get("/health")
def health():
    """Vérification que l'API répond (utilisée plus tard par Docker)."""
    return {"status": "ok"}


@app.post("/clean", response_model=list[CleanedText])
def clean(req: TextsRequest):
    """Supprime URL, mentions, emojis, HTML... et normalise les textes."""
    return [_clean(t) for t in req.texts]




#===============================================
# NLP
#=============================================