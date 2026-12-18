"""API FastAPI : nettoyage, analyse NLP et stockage des posts #Depression."""
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Query
from pymongo.errors import BulkWriteError

from . import db, nlp
from .cleaning import clean_text, extract_hashtags, normalize_text
from .config import get_settings
from .schemas import (
    AnalyzedText, CleanedText, ProcessRequest, ProcessResponse, TextsRequest,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Exécuté au démarrage : index MongoDB + chargement des modèles (une seule fois)."""
    # NOUVEAU : création des index. Si Mongo est absent, l'API démarre quand même
    # (/clean et /analyze n'en ont pas besoin)
    try:
        db.ensure_indexes()
    except Exception as exc:
        logger.warning("MongoDB indisponible au démarrage : %s", exc)
    if get_settings().load_models_on_startup:
        nlp.load_models()
    yield


app = FastAPI(
    title="Depression posts analysis API",
    description="Nettoyage, analyse de sentiment et détection de thèmes de posts #Depression.",
    version="1.0.0",
    lifespan=lifespan,  # CORRIGÉ : sans cette ligne, lifespan n'est jamais appelé
)


# ===============================================
# Nettoyage
# ===============================================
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
    """Vérifie que l'API répond, et indique si MongoDB est joignable."""
    return {"status": "ok", "mongo": db.ping()}


@app.post("/clean", response_model=list[CleanedText])
def clean(req: TextsRequest):
    """Supprime URL, mentions, emojis, HTML... et normalise les textes."""
    return [_clean(t) for t in req.texts]


# ===============================================
# NLP
# ===============================================
@app.post("/analyze", response_model=list[AnalyzedText])
def analyze(req: TextsRequest):
    """Nettoie puis analyse les textes (sentiment + thèmes), sans rien stocker."""
    cleaned = [_clean(t) for t in req.texts]
    results = nlp.analyze([c.clean_text for c in cleaned])
    return [AnalyzedText(**c.model_dump(), **r) for c, r in zip(cleaned, results)]


# ===============================================
# NOUVEAU : stockage MongoDB
# ===============================================
@app.post("/posts/process", response_model=ProcessResponse)
def process_posts(req: ProcessRequest):
    """Pipeline complet appelé par le scraper : nettoyage -> NLP -> insertion MongoDB.

    Un post déjà présent en base (même source + post_id) est ÉCARTÉ : il n'est ni
    réanalysé, ni mis à jour. Relancer le scraper ne crée donc aucun doublon.
    """
    col = db.get_collection()

    # 1. Repérer les posts déjà en base, AVANT le NLP : on ne paie pas l'inférence
    #    des modèles (l'étape coûteuse) pour des posts qu'on va de toute façon écarter
    try:
        existing = {
            (d["source"], d["post_id"])
            for d in col.find(
                {"post_id": {"$in": [p.post_id for p in req.posts]}},
                {"_id": 0, "source": 1, "post_id": 1},  # projection : seulement la clé
            )
        }
    except Exception as exc:
        logger.exception("Lecture MongoDB échouée")
        raise HTTPException(status_code=503, detail=f"MongoDB error: {exc}") from exc

    # 2. Garder uniquement les nouveaux posts (et les doublons à l'intérieur du lot)
    new_posts, seen = [], set(existing)
    for p in req.posts:
        key = (p.source, p.post_id)
        if key not in seen:
            seen.add(key)
            new_posts.append(p)

    if not new_posts:  # rien de nouveau : pas de NLP, pas d'écriture
        return ProcessResponse(received=len(req.posts), inserted=0, skipped=len(req.posts))

    # 3. Nettoyage + NLP sur les nouveaux posts uniquement, en un seul lot
    cleaned = [_clean(p.text) for p in new_posts]
    results = nlp.analyze([c.clean_text for c in cleaned])
    settings = get_settings()
    now = datetime.now(timezone.utc)

    docs = []
    for post, c, r in zip(new_posts, cleaned, results):
        docs.append({
            "post_id": post.post_id,
            "source": post.source,
            "author_id": post.author_id,
            "lang": post.lang,
            "created_at": post.created_at,
            "url": post.url,
            "metrics": post.metrics,
            "text_raw": post.text,              # gardé pour pouvoir retraiter plus tard
            "text_clean": c.clean_text,
            "text_normalized": c.normalized_text,
            "hashtags": c.hashtags,
            "sentiment": r["sentiment"],
            "themes": r["themes"],
            "dominant_theme": r["dominant_theme"],
            # Traçabilité : quels modèles ont produit ce résultat
            "models": {"sentiment": settings.sentiment_model, "themes": settings.theme_model},
            "processed_at": now,
        })

    # 4. Insertion. insert_many : toutes les écritures en UN aller-retour réseau ;
    #    ordered=False : un post en erreur ne bloque pas les autres
    try:
        inserted = len(col.insert_many(docs, ordered=False).inserted_ids)
    except BulkWriteError as exc:
        # Filet de sécurité : si deux requêtes insèrent le même post en même temps,
        # l'index unique (source, post_id) refuse le second (erreur 11000 = doublon).
        # On compte ces doublons comme écartés ; toute autre erreur est remontée.
        errors = exc.details.get("writeErrors", [])
        if any(e.get("code") != 11000 for e in errors):
            logger.exception("Écriture MongoDB échouée")
            raise HTTPException(status_code=503, detail="MongoDB write error") from exc
        inserted = exc.details.get("nInserted", 0)
    except Exception as exc:
        logger.exception("Écriture MongoDB échouée")
        raise HTTPException(status_code=503, detail=f"MongoDB error: {exc}") from exc

    return ProcessResponse(
        received=len(req.posts), inserted=inserted, skipped=len(req.posts) - inserted,
    )


@app.get("/posts")
def list_posts(
    sentiment: str | None = Query(None, examples=["negative"]),
    theme: str | None = Query(None, examples=["solitude"]),
    limit: int = Query(20, ge=1, le=200),
):
    """Liste les posts stockés, avec filtres optionnels par sentiment et par thème."""
    query: dict = {}
    if sentiment:
        query["sentiment.label"] = sentiment
    if theme:
        query["themes.label"] = theme  # Mongo cherche dans le tableau "themes"
    # {"_id": 0} : on exclut l'_id Mongo (ObjectId, non sérialisable en JSON)
    cursor = db.get_collection().find(query, {"_id": 0}).sort("created_at", -1).limit(limit)
    return list(cursor)


@app.get("/stats")
def stats():
    """Répartition des sentiments et des thèmes (pipelines d'agrégation MongoDB)."""
    col = db.get_collection()
    by_sentiment = col.aggregate([
        {"$group": {"_id": "$sentiment.label", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ])
    by_theme = col.aggregate([
        {"$unwind": "$themes"},  # 1 document par (post, thème)
        {"$group": {
            "_id": "$themes.label",
            "count": {"$sum": 1},
            "avg_score": {"$avg": "$themes.score"},
        }},
        {"$sort": {"count": -1}},
    ])
    return {
        "total_posts": col.count_documents({}),
        "by_sentiment": {d["_id"]: d["count"] for d in by_sentiment},
        "by_theme": [
            {"theme": d["_id"], "count": d["count"], "avg_score": round(d["avg_score"], 3)}
            for d in by_theme
        ],
    }