"""Collecte des tweets via l'API officielle X/Twitter v2 (endpoint « recent search »).

Deux façons d'obtenir les tweets, qui renvoient EXACTEMENT le même format :
- fetch_tweets      : vrai appel à l'API (Bearer Token avec accès à la recherche requis) ;
- fetch_mock_tweets : lit mock_tweets.json, une réponse d'exemple au format de l'API v2.

Les deux passent par la même conversion (to_post) : le jour où on a un token,
seule la source des données change, pas le reste du pipeline.
"""
import json
import logging
from pathlib import Path

import tweepy

logger = logging.getLogger(__name__)

# Champs supplémentaires demandés à l'API (par défaut elle ne renvoie que id + texte)
TWEET_FIELDS = ["created_at", "lang", "author_id", "public_metrics"]

# Réponse d'exemple, au format JSON renvoyé par GET /2/tweets/search/recent
MOCK_FILE = Path(__file__).parent / "mock_tweets.json"


def build_query(hashtag: str, lang: str | None = None) -> str:
    """Construit la requête de recherche X.
    -is:retweet : on exclut les retweets (texte en double, aucune info nouvelle)."""
    query = f"#{hashtag} -is:retweet"
    if lang:
        query += f" lang:{lang}"
    return query


def to_post(tweet: tweepy.Tweet) -> dict:
    """Convertit un objet Tweet de tweepy au format attendu par notre API (/posts/process)."""
    return {
        "post_id": str(tweet.id),
        "source": "twitter",
        "text": tweet.text,
        "author_id": str(tweet.author_id) if tweet.author_id else None,
        "lang": tweet.lang,
        "created_at": tweet.created_at.isoformat() if tweet.created_at else None,
        "url": f"https://x.com/i/web/status/{tweet.id}",
        "metrics": tweet.public_metrics or {},  # likes, retweets, réponses...
    }


def fetch_tweets(bearer_token: str, hashtag: str, limit: int, lang: str | None = None) -> list[dict]:
    """Vrai appel à l'API : jusqu'à `limit` tweets récents contenant le hashtag."""
    # wait_on_rate_limit : en cas de quota atteint (429), tweepy attend au lieu de planter
    client = tweepy.Client(bearer_token=bearer_token, wait_on_rate_limit=True)
    query = build_query(hashtag, lang)
    logger.info("Recherche X : %r (max %d tweets)", query, limit)

    # Paginator : enchaîne automatiquement les pages de résultats
    paginator = tweepy.Paginator(
        client.search_recent_tweets,
        query=query,
        tweet_fields=TWEET_FIELDS,
        max_results=min(100, max(10, limit)),  # l'API impose entre 10 et 100 par page
    )
    try:
        return [to_post(t) for t in paginator.flatten(limit=limit)]
    except tweepy.Unauthorized as exc:   # 401
        raise RuntimeError("Bearer Token invalide (401)") from exc
    except tweepy.Forbidden as exc:      # 403
        raise RuntimeError(
            "Accès refusé (403) : le niveau d'accès de l'application X ne permet pas la recherche"
        ) from exc


def fetch_mock_tweets(hashtag: str, limit: int, lang: str | None = None) -> list[dict]:
    """Mode démo, sans token : lit une réponse d'exemple de l'API v2.

    tweepy.Tweet(data) est exactement l'objet que tweepy construit à partir de la
    réponse de l'API réelle : on teste donc la même conversion (to_post).
    """
    response = json.loads(MOCK_FILE.read_text(encoding="utf-8"))
    tweets = [tweepy.Tweet(d) for d in response["data"]]

    # On reproduit les filtres que l'API applique côté serveur (hashtag, langue)
    tag = f"#{hashtag}".lower()
    tweets = [t for t in tweets if tag in t.text.lower() and (not lang or t.lang == lang)]
    logger.info("Mode démo : %d tweets d'exemple lus dans %s", len(tweets), MOCK_FILE.name)
    return [to_post(t) for t in tweets[:limit]]
