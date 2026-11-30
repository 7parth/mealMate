"""Unified language lexicon loader & text normalization helpers."""

from __future__ import annotations

import re
import unicodedata

from app.lang.en import LEXICON as EN_LEXICON
from app.lang.hi import LEXICON as HI_LEXICON
from app.lang.hinglish import LEXICON as HINGLISH_LEXICON
from app.lang.mr import LEXICON as MR_LEXICON

LEXICONS: dict[str, dict] = {
    "en-IN": EN_LEXICON,
    "hi-IN": HI_LEXICON,
    "mr-IN": MR_LEXICON,
    "hinglish": HINGLISH_LEXICON,
}

REQUIRED_KEYS = {
    "code", "yes", "no", "cancel", "confirmOrder", "checkout", "add", "remove",
    "more", "makeIt", "cart", "ordinals", "numbers", "budgetPatterns",
    "vegWords", "nonVegWords", "dishSynonyms", "addressAliases", "replies",
}

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def normalize_text(text: str) -> str:
    """Unicode NFC, unify Devanagari digits, lowercase, strip punctuation, collapse spaces."""
    nfc = unicodedata.normalize("NFC", text)
    digits = nfc.translate(_DEVANAGARI_DIGITS).lower()
    no_punct = re.sub(r"[^\w\s\u0900-\u097F₹]", " ", digits)
    return re.sub(r"\s+", " ", no_punct).strip()


def get_lexicon(lang: str) -> dict:
    return LEXICONS.get(lang, EN_LEXICON)


def reply_text(lang: str, key: str, **kwargs: object) -> str:
    lex = get_lexicon(lang)
    tmpl = lex["replies"].get(key) or EN_LEXICON["replies"][key]
    return tmpl.format(**kwargs) if kwargs else tmpl
