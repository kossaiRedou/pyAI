"""Script de collecte : récupère les tweets #Depression et les envoie à l'API,
qui les nettoie, les analyse et les stocke dans MongoDB.

Mode démo (sans token) : les tweets viennent de mock_tweets.json, une réponse
d'exemple au format de l'API officielle X v2.

Lancement (depuis le dossier scraper/) : python main.py
Configuration : variables d'environnement (voir .env.example).
"""
import logging
import os
import sys
import time

import requests

from twitter import fetch_mock_tweets

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("scraper")

# En local l'API est sur le port 8001 ; dans Docker ce sera http://api:8000
API_URL = os.getenv("API_URL", "http://localhost:8001").rstrip("/")
HASHTAG = os.getenv("SCRAPER_HASHTAG", "Depression").lstrip("#")
LANG = os.getenv("TWITTER_LANG") or None             # vide = toutes les langues
LIMIT = int(os.getenv("SCRAPER_LIMIT", "100"))
BATCH_SIZE = int(os.getenv("SCRAPER_BATCH_SIZE", "32"))
INTERVAL = int(os.getenv("SCRAPER_INTERVAL_SECONDS", "0"))  # 0 = une seule collecte


def wait_for_api(timeout: int = 900) -> None:
    """Attend que l'API réponde : au démarrage elle charge les modèles NLP
    (plusieurs minutes la première fois, le temps du téléchargement)."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if requests.get(f"{API_URL}/health", timeout=5).ok:
                logger.info("API disponible sur %s", API_URL)
                return
        except requests.RequestException:
            pass
        logger.info("En attente de l'API...")
        time.sleep(10)
    raise RuntimeError(f"API injoignable après {timeout}s")


def send_batch(posts: list[dict], retries: int = 3) -> dict:
    """Envoie un lot à l'API, avec plusieurs essais en cas d'erreur réseau / serveur."""
    for attempt in range(1, retries + 1):
        try:
            # timeout long : l'API fait tourner les modèles NLP sur tout le lot
            resp = requests.post(f"{API_URL}/posts/process", json={"posts": posts}, timeout=600)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as exc:
            logger.warning("Lot refusé (essai %d/%d) : %s", attempt, retries, exc)
            time.sleep(5 * attempt)  # backoff : on attend un peu plus à chaque essai
    raise RuntimeError("Échec d'envoi du lot après plusieurs essais")


def run_once() -> None:
    """Une collecte complète : récupération des tweets, puis envoi à l'API par lots."""
    posts = fetch_mock_tweets(HASHTAG, LIMIT, LANG)
    logger.info("%d tweets collectés", len(posts))

    totals = {"received": 0, "inserted": 0, "skipped": 0}
    for i in range(0, len(posts), BATCH_SIZE):
        result = send_batch(posts[i:i + BATCH_SIZE])
        for key in totals:
            totals[key] += result.get(key, 0)
        logger.info("Lot %d traité : %s", i // BATCH_SIZE + 1, result)
    logger.info("Collecte terminée : %s", totals)


def main() -> int:
    wait_for_api()
    while True:
        try:
            run_once()
        except Exception:
            logger.exception("Erreur pendant la collecte")
            if not INTERVAL:
                return 1  # code de sortie non nul : Docker sait que ça a échoué
        if not INTERVAL:
            return 0
        logger.info("Prochaine collecte dans %ds", INTERVAL)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    sys.exit(main())
