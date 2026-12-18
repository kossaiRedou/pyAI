"""API FastAPI : nettoyage  analyse NLP) des posts #Depression."""
import logging
from contextlib import asynccontextmanager
from . import nlp
from .config import get_settings
from .schemas import AnalyzedText, CleanedText, TextsRequest
from fastapi import FastAPI
from .cleaning import clean_text, extract_hashtags, normalize_text #fonction dejà declarées


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("api")


#Chargement des modèles au démarrage
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Exécuté au démarrage de l'API : on charge les modèles une seule fois,
    pour que la première requête ne soit pas lente (plusieurs secondes sinon)."""
    if get_settings().load_models_on_startup:
        nlp.load_models()
    yield  # l'API tourne ; ce qui suivrait le yield s'exécuterait à l'arrêt
    
    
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
# NLP: nouvel endpoint
#=============================================
@app.post("/analyze", response_model=list[AnalyzedText])
def analyze(req: TextsRequest):
    """Nettoie puis analyse les textes (sentiment + thèmes), sans rien stocker."""
    cleaned = [_clean(t) for t in req.texts]
    # On envoie clean_text (et non le texte brut) aux modèles
    results = nlp.analyze([c.clean_text for c in cleaned])
    return [AnalyzedText(**c.model_dump(), **r) for c, r in zip(cleaned, results)]