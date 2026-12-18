"""Accès à MongoDB."""
from functools import lru_cache

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.collection import Collection

from .config import get_settings


@lru_cache  # un seul client pour toute l'appli (il gère lui-même un pool de connexions)
def get_client() -> MongoClient:
    # serverSelectionTimeoutMS : échoue au bout de 5 s si Mongo est injoignable
    # (au lieu de 30 s par défaut)
    return MongoClient(get_settings().mongo_uri, serverSelectionTimeoutMS=5000)


def get_collection() -> Collection:
    settings = get_settings()
    return get_client()[settings.mongo_db][settings.mongo_collection]


def ensure_indexes() -> None:
    """Crée les index (sans effet s'ils existent déjà)."""
    col = get_collection()
    # Index UNIQUE (source, post_id) : un même post ne peut pas être stocké deux fois,
    # même si le scraper est relancé -> traitement idempotent
    col.create_index([("source", ASCENDING), ("post_id", ASCENDING)], unique=True)
    # Index pour accélérer les filtres de GET /posts et les stats
    col.create_index([("sentiment.label", ASCENDING)])
    col.create_index([("themes.label", ASCENDING)])
    col.create_index([("created_at", DESCENDING)])


def ping() -> bool:
    """True si MongoDB répond (utilisé par /health)."""
    try:
        get_client().admin.command("ping")
        return True
    except Exception:
        return False