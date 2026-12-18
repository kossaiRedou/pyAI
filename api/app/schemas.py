"""Schémas Pydantic : format des requêtes et des réponses de l'API."""
from pydantic import BaseModel, Field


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