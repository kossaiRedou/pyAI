"""Configuration de l'API, lue depuis les variables d'environnement (ou le fichier .env).

Aucune valeur n'est codée en dur dans le code : on peut changer de modèle ou de
seuil sans modifier une seule ligne (pratique avec Docker).
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Les noms de variables d'environnement correspondent aux attributs, en
    # majuscules : SENTIMENT_MODEL, THEME_THRESHOLD...
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Modèles MULTILINGUES : les posts #Depression sont en anglais, en français, etc.
    # Par défaut, les versions légères (démarrage rapide). Versions plus précises
    # à mettre dans le .env pour la version finale :
    #   SENTIMENT_MODEL=cardiffnlp/twitter-xlm-roberta-base-sentiment
    #   THEME_MODEL=MoritzLaurer/mDeBERTa-v3-base-mnli-xnli

    # MongoDB : en local "localhost" ; dans Docker, ce sera "mongo" (nom du service)
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db: str = "depression_analysis"
    mongo_collection: str = "posts"
    
    
    # Sentiment à 3 classes (positive / neutral / negative), DistilBERT multilingue
    sentiment_model: str = "lxyuan/distilbert-base-multilingual-cased-sentiments-student"

    # Modèle NLI multilingue (entraîné sur MNLI + XNLI) pour le zero-shot des thèmes
    theme_model: str = "MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli"

    # Score minimal pour qu'un thème soit retenu
    theme_threshold: float = 0.5

    # Nombre de textes traités en même temps par les modèles
    batch_size: int = 16

    # Charger les modèles au démarrage (et non à la première requête)
    load_models_on_startup: bool = True


@lru_cache  # un seul objet Settings pour toute l'application
def get_settings() -> Settings:
    return Settings()