"""Nettoyage et normalisation des textes issus des réseaux sociaux.

Chaque texte produit deux sorties :

- clean_text      : texte débarrassé du « bruit » (URL, mentions, emojis, HTML...).
                    On GARDE la casse et la ponctuation : c'est ce texte qui part aux
                    modèles Hugging Face, et un transformer s'en sert pour comprendre
                    l'émotion ("NO!!!" n'a pas la même intensité que "no").

- normalized_text : forme canonique (minuscules, sans accents, sans ponctuation).
                    Sert aux recherches par mot-clé, à la déduplication et aux stats.
"""
import html
import re
import unicodedata

import emoji

# ---------------------------------------------------------------------------
# Expressions régulières, compilées une seule fois au chargement du module
# (plus performant que de les recompiler à chaque appel).
# ---------------------------------------------------------------------------

# Liens : "http://...", "https://..." ou "www...." jusqu'au prochain espace (\S+)
URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)

# Mentions : "@" suivi de lettres, chiffres ou "_" (ex. @john_doe)
MENTION_RE = re.compile(r"@\w+")

# Hashtags : le groupe (\w+) capture le mot SANS le "#" (ex. #Depression -> Depression)
HASHTAG_RE = re.compile(r"#(\w+)")

# Préfixe complet de retweet en début de texte : "RT @auteur: ", "RT: ", "RT "...
# \b évite de couper un mot qui commence par "rt" ; (@\w+)? prend la mention de
# l'auteur d'origine, sinon le ":" qui la suit resterait orphelin après nettoyage
RETWEET_RE = re.compile(r"^\s*RT\b\s*(@\w+)?\s*:?\s*", re.IGNORECASE)

# Balises HTML : tout ce qui est entre < et > (ex. <br>, <a href="...">)
HTML_TAG_RE = re.compile(r"<[^>]+>")

# Caractère répété 3 fois ou plus : (.) capture un caractère, \1{2,} au moins
# 2 répétitions de ce même caractère. "soooo" -> "soo", "!!!!" -> "!!"
REPEATED_CHARS_RE = re.compile(r"(.)\1{2,}")

# Ponctuation : tout ce qui n'est ni un caractère de mot (\w) ni un espace (\s)
PUNCT_RE = re.compile(r"[^\w\s]")

# Suite d'espaces, tabulations ou retours à la ligne
WHITESPACE_RE = re.compile(r"\s+")


def extract_hashtags(text: str) -> list[str]:
    """Liste des hashtags du texte : en minuscules, sans doublons, triés.

    Exemple : "#Depression and #depression #Anxiety" -> ["anxiety", "depression"]
    """
    # Un set {...} élimine les doublons ; "or ''" protège contre text=None
    return sorted({tag.lower() for tag in HASHTAG_RE.findall(text or "")})


def clean_text(text: str) -> str:
    """Supprime les caractères inutiles tout en gardant le sens du texte.

    L'ordre des opérations est important (voir les commentaires).
    """
    # 1. Texte vide ou None : rien à nettoyer
    if not text:
        return ""

    # 2. Décoder les entités HTML EN PREMIER ("&amp;" -> "&"), sinon "&amp;"
    #    serait plus tard traité comme du texte ou de la ponctuation
    text = html.unescape(text)

    # 3. Supprimer le bruit propre aux réseaux sociaux. On remplace par un espace
    #    (et non par "") pour ne pas coller deux mots entre eux ; les espaces en
    #    trop sont supprimés à l'étape 7.
    text = HTML_TAG_RE.sub(" ", text)
    text = RETWEET_RE.sub("", text)
    text = URL_RE.sub(" ", text)
    text = MENTION_RE.sub(" ", text)

    # 4. Supprimer les emojis (la librairie "emoji" connaît toute la liste Unicode,
    #    bien plus fiable qu'une regex écrite à la main)
    text = emoji.replace_emoji(text, replace=" ")

    # 5. Hashtags : on garde le mot sans le "#", car "#Depression" ou "#Loneliness"
    #    portent du sens pour le modèle. \1 = le mot capturé par le groupe (\w+)
    text = HASHTAG_RE.sub(r"\1", text)

    # 6. Normalisation Unicode NFKC : unifie les variantes d'un même caractère
    #    (ex. lettres "stylisées" 𝗯𝗼𝗹𝗱 -> bold, ligature "ﬁ" -> "fi"),
    #    puis réduction des lettres répétées ("soooo" -> "soo")
    text = unicodedata.normalize("NFKC", text)
    text = REPEATED_CHARS_RE.sub(r"\1\1", text)

    # 7. Plusieurs espaces / retours à la ligne -> un seul espace, et pas
    #    d'espace en début ni en fin de texte
    return WHITESPACE_RE.sub(" ", text).strip()


def normalize_text(text: str) -> str:
    """Forme canonique : minuscules, sans accents, sans ponctuation.

    Exemple : "Je me sens TRÈS seul... #Dépression" -> "je me sens tres seul depression"
    """
    # On repart du texte nettoyé, mis en minuscules
    text = clean_text(text).lower()

    # Suppression des accents : NFKD décompose "é" en "e" + accent "combinant" ;
    # on garde ensuite uniquement les caractères qui ne sont pas des accents
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))

    # Ponctuation -> espace, puis on réduit les espaces
    text = PUNCT_RE.sub(" ", text)
    return WHITESPACE_RE.sub(" ", text).strip()
