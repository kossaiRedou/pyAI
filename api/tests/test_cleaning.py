"""Tests unitaires du module de nettoyage.

Lancer depuis le dossier api/ :  ..\\venv\\Scripts\\python -m pytest -v
"""
from app.cleaning import clean_text, extract_hashtags, normalize_text


def test_removes_urls_mentions_emojis():
    # Cas typique d'un tweet : retweet, mention, emojis, lien raccourci, hashtag,
    # et lettres répétées
    raw = "RT @john_doe: Feeling soooo empty today 😔💔 https://t.co/abc123 #Depression"
    assert clean_text(raw) == "Feeling soo empty today Depression"


def test_html_entities():
    # Entité HTML décodée, balise supprimée, espaces multiples réduits
    assert clean_text("Me &amp; my   therapist<br>today") == "Me & my therapist today"


def test_normalize():
    # Minuscules, accents et ponctuation supprimés
    assert normalize_text("Je me sens TRÈS seul... #Dépression") == "je me sens tres seul depression"


def test_hashtags():
    # Doublons (casse différente) fusionnés, résultat trié
    assert extract_hashtags("#Depression and #depression #Anxiety") == ["anxiety", "depression"]


def test_empty():
    # Pas d'erreur sur un texte vide
    assert clean_text("") == ""
    assert normalize_text("   ") == ""
