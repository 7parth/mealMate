"""Script-aware Indian-English & Devanagari phonetic encoding (Phase 1).

Pipeline:
  normalize -> script_of(text) -> transliterate Devanagari spans to phonetic Roman
  (leaving Latin tokens intact for code-mixed inputs) -> English-style spelling
  folds (x->ks, ph->f, w/v, doubled letters, -ey->e) -> phonetic key & skeleton.

Default transliterator is dependency-free with Hindi/Marathi schwa deletion,
nukta folding, conjunct handling, and Devanagari digit mapping. An optional
adapter for AI4Bharat IndicXlit (ai4bharat-transliteration, src_script_type="indic")
is available behind `USE_INDIC_XLIT=1` and never required at runtime.
"""

from __future__ import annotations

from functools import lru_cache
import os
import re
from typing import Literal, Optional


ScriptType = Literal["latin", "devanagari", "mixed", "other"]

_DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

_INDEP_VOWELS: dict[str, str] = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
    "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
    "ऑ": "o", "ऍ": "e", "ॲ": "a",
}

_MATRAS: dict[str, str] = {
    "ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
    "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
    "ॉ": "o", "ॅ": "e",
}

_NASALS: dict[str, str] = {
    "ं": "n", "ँ": "n", "ः": "h",
}

_CONSONANTS: dict[str, str] = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "ळ": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    # Nukta precomposed / decomposed targets
    "क़": "k", "ख़": "kh", "ग़": "g", "ज़": "z", "फ़": "f",
    "ड़": "d", "ढ़": "dh", "य़": "y",
}

_VIRAMA = "्"
_NUKTA = "़"

# Special conjuncts
_CONJUNCTS: dict[str, str] = {
    "क्ष": "ksh",
    "ज्ञ": "gya",
    "त्र": "tr",
    "श्र": "shr",
}

# Cross-script phonetic aliases for common borrowed food/campus terms
CROSS_SCRIPT_ALIASES: dict[str, str] = {
    "व्हेज": "veg",
    "वेज": "veg",
    "बिर्याणी": "biryani",
    "बिरयानी": "biryani",
    "बिरयाणी": "biryani",
    "हॉस्टेल": "hostel",
    "होस्टल": "hostel",
    "गेट": "gate",
    "ब्लॉक": "block",
    "कैंटीन": "canteen",
    "कॅन्टीन": "canteen",
    "चाय": "chai",
    "नूडल्स": "noodles",
    "बर्गर": "burger",
    "फ्रँकी": "frankie",
    "फ्रैंकी": "frankie",
    "पराठा": "paratha",
    "ऑर्डर": "order",
}

_XLIT_ENGINE = None
_XLIT_TRIED = False


def _get_indic_xlit():
    """Optional AI4Bharat IndicXlit adapter behind USE_INDIC_XLIT=1."""
    global _XLIT_ENGINE, _XLIT_TRIED
    if os.getenv("USE_INDIC_XLIT", "0") != "1":
        return None
    if _XLIT_TRIED:
        return _XLIT_ENGINE
    _XLIT_TRIED = True
    try:
        from ai4bharat.transliteration import XlitEngine  # type: ignore

        _XLIT_ENGINE = XlitEngine(src_script_type="indic", beam_width=4, rescore=True)
    except Exception:
        _XLIT_ENGINE = None
    return _XLIT_ENGINE


def _is_devanagari_char(ch: str) -> bool:
    return "\u0900" <= ch <= "\u097f"


def script_of(text: str) -> ScriptType:
    """Detect script composition of `text`: latin, devanagari, mixed, or other."""
    has_dev = False
    has_lat = False
    for ch in text or "":
        if _is_devanagari_char(ch):
            has_dev = True
        elif ("a" <= ch <= "z") or ("A" <= ch <= "Z"):
            has_lat = True
        if has_dev and has_lat:
            return "mixed"
    if has_dev:
        return "devanagari"
    if has_lat:
        return "latin"
    return "other"


def _transliterate_dev_word_rule_based(word: str) -> str:
    """Transliterate a single Devanagari word with schwa deletion, nukta folding, and conjuncts."""
    w = (word or "").translate(_DEV_DIGITS).strip()
    if not w:
        return ""
    if w in CROSS_SCRIPT_ALIASES:
        return CROSS_SCRIPT_ALIASES[w]

    # Parse into syllable units: (roman_text, has_inherent_schwa, is_consonant_unit)
    units: list[tuple[str, bool]] = []
    i = 0
    n = len(w)

    while i < n:
        # Check 3-char conjuncts like क्ष, ज्ञ, त्र, श्र
        if i + 2 < n and w[i : i + 3] in _CONJUNCTS:
            conj = _CONJUNCTS[w[i : i + 3]]
            i += 3
            if i < n and w[i] == _VIRAMA:
                units.append((conj, False))
                i += 1
            elif i < n and w[i] in _MATRAS:
                units.append((conj + _MATRAS[w[i]], False))
                i += 1
            else:
                units.append((conj, True))
            continue

        ch = w[i]
        # Nukta folding (base consonant + nukta)
        cons: Optional[str] = None
        step = 1
        if i + 1 < n and w[i + 1] == _NUKTA and (ch + _NUKTA) in _CONSONANTS:
            cons = _CONSONANTS[ch + _NUKTA]
            step = 2
        elif ch in _CONSONANTS:
            cons = _CONSONANTS[ch]

        if cons is not None:
            i += step
            if i < n and w[i] == _VIRAMA:
                units.append((cons, False))
                i += 1
            elif i < n and w[i] in _MATRAS:
                units.append((cons + _MATRAS[w[i]], False))
                i += 1
            else:
                units.append((cons, True))
            continue

        if ch in _INDEP_VOWELS:
            units.append((_INDEP_VOWELS[ch], False))
            i += 1
            continue

        if ch in _NASALS:
            units.append((_NASALS[ch], False))
            i += 1
            continue

        if ch.isalnum():
            units.append((ch.lower(), False))
        i += 1

    # Hindi/Marathi schwa deletion:
    # 1. Word-final inherent schwa is deleted unless word has <= 1 unit.
    # 2. Medial inherent schwa in unit k is deleted if unit k-1 has a vowel (not virama)
    #    and unit k+1 is a consonant unit with a following vowel/matra.
    out: list[str] = []
    num_units = len(units)
    for idx, (text_u, has_schwa) in enumerate(units):
        out.append(text_u)
        if not has_schwa:
            continue
        is_last = idx == num_units - 1
        if is_last and num_units > 1:
            # Keep final 'a' only if preceded by virama-joined conjunct (e.g. 'pta')
            if idx > 0 and not units[idx - 1][1] and units[idx - 1][0] in {"t", "d", "k", "r"}:
                pass
            continue
        # Medial schwa deletion rule
        if 0 < idx < num_units - 1:
            prev_had_vowel = units[idx - 1][1] or units[idx - 1][0][-1:] in "aeiou"
            next_has_vowel = not units[idx + 1][1] and units[idx + 1][0] not in {"n", "h"}
            if prev_had_vowel and next_has_vowel and idx + 1 < num_units:
                continue
        out.append("a")

    return "".join(out)


def devanagari_to_phonetic_roman(text: str) -> str:
    """Transliterate only Devanagari spans in `text`, preserving Latin tokens."""
    if not text:
        return ""
    s = text.translate(_DEV_DIGITS)
    xlit = _get_indic_xlit()

    tokens = re.split(r"(\s+)", s)
    out: list[str] = []
    for tok in tokens:
        if not tok or tok.isspace():
            out.append(tok)
            continue
        if any(_is_devanagari_char(c) for c in tok):
            # Split punctuation around token
            m = re.match(r"^([^\w\u0900-\u097f]*)([\w\u0900-\u097f]+)([^\w\u0900-\u097f]*)$", tok)
            if m:
                pre, core, post = m.groups()
                if core in CROSS_SCRIPT_ALIASES:
                    roman = CROSS_SCRIPT_ALIASES[core]
                elif xlit is not None:
                    try:
                        res = xlit.translit_word(core, topk=1)
                        roman = (res.get("hi") or res.get("mr") or [_transliterate_dev_word_rule_based(core)])[0]
                    except Exception:
                        roman = _transliterate_dev_word_rule_based(core)
                else:
                    roman = _transliterate_dev_word_rule_based(core)
                out.append(f"{pre}{roman}{post}")
            else:
                out.append(_transliterate_dev_word_rule_based(tok))
        else:
            out.append(tok)
    return "".join(out)


def normalize_for_phonetics(text: str) -> str:
    """Normalize -> detect script -> transliterate Devanagari spans -> English folds."""
    raw = (text or "").strip().translate(_DEV_DIGITS)
    if not raw:
        return ""
    sc = script_of(raw)
    if sc in ("devanagari", "mixed"):
        raw = devanagari_to_phonetic_roman(raw)
    return raw.lower()


@lru_cache(maxsize=4096)
def phonetic_encode(text: str) -> str:
    """Script-aware Indian-English acoustic-phonetic skeleton for a word or phrase."""
    roman = normalize_for_phonetics(text)
    s = re.sub(r"[^a-z0-9\s]", " ", roman).strip()
    if not s:
        return ""

    replacements = (
        ("tion", "sn"),
        ("sion", "sn"),
        ("dge", "j"),
        ("tch", "j"),
        ("wh", "v"),
        ("ph", "f"),
        ("th", "t"),
        ("dh", "d"),
        ("bh", "b"),
        ("gh", "g"),
        ("kh", "k"),
        ("sh", "s"),
        ("ch", "j"),
        ("ck", "k"),
        ("qu", "k"),
        ("ee", "i"),
        ("oo", "u"),
        ("aa", "a"),
    )
    for src, dst in replacements:
        s = s.replace(src, dst)

    tokens_out: list[str] = []
    for tok in s.split():
        if not tok:
            continue
        if tok.isdigit():
            tokens_out.append(tok)
            continue
        # English-style spelling folds: -ey->e, w/v, q/k, x/ks, z/s, soft g->j
        tok = re.sub(r"ey$", "e", tok)
        tok = tok.replace("w", "v").replace("q", "k").replace("x", "ks").replace("z", "s")
        tok = re.sub(r"g(?=[eiy]|$)", "j", tok)
        head = tok[0]
        tail = re.sub(r"[aeiouyh]", "", tok[1:])
        skel = head + tail
        skel = re.sub(r"(.)\1+", r"\1", skel)
        tokens_out.append(skel)
    return " ".join(tokens_out)
