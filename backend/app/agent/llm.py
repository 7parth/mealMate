"""Replaceable LLM interface for intent extraction.

The public surface is one function:

    extract_intent(text: str, context: ConversationContext) -> IntentResult

When LLM_PROVIDER=none (or the key is absent) the rule-based fallback is used.
It handles English, Hindi, and Marathi vocabulary (including Devanagari digits)
for unit-tested flows without any API key.

Supported LLM_PROVIDER values: openai | anthropic | gemini | sarvam | none
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional

from rapidfuzz import fuzz, process
from rapidfuzz.distance import Levenshtein

from app.config import settings
from app.db.models import DietType, Platform, SpiceLevel
from app.lang import LEXICONS, normalize_text


# ── Shared data structures ─────────────────────────────────────────────────────

@dataclass
class ConversationContext:
    """Snapshot of what the agent knows so far, passed to the LLM for context."""
    session_id: str
    turn_history: list[dict]          # [{"role": "user"|"assistant", "content": str}]
    current_dish: Optional[str] = None
    current_quantity: Optional[int] = None
    current_address: Optional[str] = None
    current_platform: Optional[Platform] = None
    pending_confirmation: bool = False


@dataclass
class IntentResult:
    """Structured intent extracted from one user utterance."""

    # Primary intent
    intent: str = "unknown"
    # Values: search | add_to_cart | confirm_order | cancel | correct |
    #         set_quantity | set_address | select_result | greeting |
    #         group_order | group_add_member | ask_repeat | unknown

    # Extracted slots (None = not mentioned / unchanged)
    dish_name: Optional[str] = None
    quantity: Optional[int] = None
    address: Optional[str] = None
    result_index: Optional[int] = None   # 0-based: "first one" → 0
    platform_preference: Optional[Platform] = None
    prefer_veg: Optional[bool] = None
    max_spice: Optional[SpiceLevel] = None
    budget_rupees: Optional[float] = None
    person_name: Optional[str] = None    # group orders — which person this item is for
    detected_language: Optional[str] = None  # "mr-IN" | "hi-IN" | "en-IN" | None
    sort_by: Optional[str] = None            # "cheapest" | "fastest" | "rating"
    vague_suggestion: Optional[str] = None   # disambiguation prompt for vague queries
    remove_dish: Optional[str] = None        # dish to remove ("forget the roti")
    delta_quantity: Optional[int] = None     # relative qty change (+1 for "one more", -1 for "remove one")
    invite_code: Optional[str] = None        # 6-char Dabba squad invite code
    drop_point_label: Optional[str] = None   # matched Dabba drop_points.label
    vote_item_key: Optional[str] = None      # Dabba weekly menu item key to vote for

    # Group order: pre-parsed list of members (LLM only)
    group_members: list[dict] = field(default_factory=list)

    # Confirmation signals
    is_confirmation: bool = False        # "yes", "haan order karo", "हो ऑर्डर करा", "होय", "हो"
    is_cancellation: bool = False        # "cancel", "stop", "ruko", "थांबा", "नहीं", "नाही"

    # Allergy flag — triggers a safety disclaimer
    allergy_mentioned: bool = False

    # Raw LLM confidence (0–1); rule-based always returns 1.0
    confidence: float = 1.0

    # Human-readable explanation for debugging
    debug_note: str = ""


# ── Normalization helpers ──────────────────────────────────────────────────────

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def _normalize_digits(text: str) -> str:
    """Convert Devanagari digits (०-९) to ASCII (0-9)."""
    return text.translate(_DEVANAGARI_DIGITS)


def _has_devanagari_word(text: str, phrase: str) -> bool:
    """Match a Devanagari word/phrase respecting Devanagari character boundaries.

    Avoids matching 'हो' inside 'होस्टेल'.
    """
    pattern = rf"(?<![\u0900-\u097F]){re.escape(phrase)}(?![\u0900-\u097F])"
    return bool(re.search(pattern, text))


def _phonetic_normalize(text: str) -> str:
    """Normalize Hinglish/Marathlish phonetic and elongation variants."""
    t = re.sub(r"[^\w\s]", " ", text.lower()).strip()
    t = re.sub(r"\s+", " ", t)
    t = t.replace("ph", "f").replace("ee", "i").replace("oo", "u").replace("aa", "a")
    # Collapse repeated adjacent letters: "haaan" -> "han", "yess" -> "yes"
    return "".join(ch for i, ch in enumerate(t) if i == 0 or ch != t[i - 1])


def _detect_language(text: str) -> Optional[str]:
    """Detect Marathi vs Hindi from Devanagari script or Romanized markers."""
    if re.search(r"[\u0900-\u097F]", text):
        marathi_markers = [
            "मला", "आहे", "हवी", "हवे", "रुपयांच्या", "रुपयांमध्ये", "च्या आत",
            "च्या खाली", "पेक्षा कमी", "नको", "नाही", "होय", "थांबा", "व्हेज",
            "बिर्याणी", "करा", "होस्टेल", "माझ्या जवळ", "पहिला", "दुसरा", "तिसरा",
        ]
        for marker in marathi_markers:
            if _has_devanagari_word(text, marker) or marker in text:
                return "mr-IN"
        return "hi-IN"

    # Romanized Marathi / Hindi detection
    t = f" {text.lower().strip()} "
    mr_roman = (
        "mala", "havi", "hava", "have", "ave", "hwe", "pahije",
        "madhe", "chya aat", "hoy", "nako", "aahe", "ahe", "thamba",
    )
    if any(re.search(rf"\b{re.escape(w)}\b", t) for w in mr_roman):
        return "mr-IN"

    hi_roman = (
        "mujhe", "chahiye", "han", "haan", "hanji", "haanji", "nahi", "nhi",
        "karo", "kar do", "kardo", "theek hai", "thik hai", "ke andar", "se kam", "ruko",
    )
    if any(re.search(rf"\b{re.escape(w)}\b", t) for w in hi_roman):
        return "hi-IN"

    return None


# ── Confirmation / cancellation vocabulary ─────────────────────────────────────

_CONFIRM_PATTERNS = [
    r"\byes\b",
    r"\byeah\b",
    r"\byep\b",
    r"\bokay\b",
    r"^\s*ok\s*$",
    r"\bsure\b",
    r"\bhaan\b.*\border\b",   # "haan order karo"
    r"\bhan\b.*\border\b",
    r"\bkar\s*do\b",
    r"\bkardo\b",
    r"\border\s+karo\b",
    r"\btheek\s+hai\b",
    r"\bthik\s+hai\b",
    r"^\s*(?:han|haan|ha|hanji|haanji|hoy|ho)\s*$",
]
# Devanagari phrases checked with Devanagari word boundaries
_CONFIRM_DEVANAGARI = ["हो ऑर्डर करा", "ठीक आहे", "ठीक है", "कर दो", "होय", "हो", "हाँ", "हां"]
_CONFIRM_COLLOQUIAL = [
    "yes", "yeah", "ok", "okay", "sure", "han", "haan", "ha",
    "hanji", "haanji", "hoy", "ho", "theek hai", "thik hai", "kar do", "order karo",
]

_CANCEL_PATTERNS = [
    r"\bcancel\b",
    r"\bstop\b",
    r"\bruko\b",
    r"\bthamba\b",
    r"\bband\b.*\bkaro\b",
    r"\bmat\s+karo\b",
    r"\bnahi\b",
    r"\bnhi\b",
    r"\bnako\b",
    r"^\s*no\s*$",
]
# Devanagari cancel words
_CANCEL_DEVANAGARI = ["थांबा", "नहीं", "नाही", "नको", "रद्द", "मत करो"]
_CANCEL_COLLOQUIAL = ["no", "cancel", "stop", "ruko", "thamba", "nahi", "nhi", "nako", "mat karo"]

_ALLERGY_PATTERNS = [
    r"\ballerg",
    r"\bnut\b.*\ballerg",
    r"\bdairy.free\b",
    r"\bgluten.free\b",
    r"\blactose\b",
]

_ORDINAL_MAP = {
    "first one": 0, "first": 0, "1st": 0, "pehla": 0, "पहिला": 0, "पहला": 0, "पहली वाली": 0, "पहला वाला": 0,
    "second one": 1, "second": 1, "2nd": 1, "doosra": 1, "दुसरा": 1, "दूसरा": 1, "दुसरा वाला": 1, "दूसरा वाला": 1, "दूसरी वाली": 1,
    "third one": 2, "third": 2, "3rd": 2, "teesra": 2, "तिसरा": 2, "तीसरा": 2, "तीसरा वाला": 2, "तिसरा वाला": 2,
    "last one": -1, "last": -1, "आखिरी": -1, "शेवटचा": -1,
}

_SPICE_MAP = {
    r"\bless.spic": SpiceLevel.mild,
    r"\bmild\b": SpiceLevel.mild,
    r"\bsaada\b": SpiceLevel.mild,
    r"\bmedium\b": SpiceLevel.medium,
    r"\bnormal.spic": SpiceLevel.medium,
    r"\bhot\b": SpiceLevel.hot,
    r"\bspicy\b": SpiceLevel.hot,
    r"\bvery.hot\b": SpiceLevel.very_hot,
    r"\bextra.spic": SpiceLevel.very_hot,
    r"\bbahut.teekha\b": SpiceLevel.very_hot,
}

_GROUP_PATTERNS = [
    r'\bgroup\s+order\b',
    r'\border\s+for\s+\d+\s+people\b',
    r'\bwe\s+are\s+ordering\b',
    r'\border\s+together\b',
    r'\bmultiple\s+people\b',
    r'\bsaath\s+mein\s+order\b',
]

# Pattern to extract "Name wants Dish" pairs — works case-insensitively
# so "alice wants dosa and bob wants chicken" is handled correctly.
_MEMBER_RE = re.compile(
    r'([A-Za-z][a-z]{1,19})\s+(?:wants?|will\s+have|ke\s+liye|chahiye)\s+([\w\s]+?)(?:\s*,|\s+and\b|$)',
    re.IGNORECASE
)

_VEG_PATTERNS = [r"\bveg\b", r"\bvegetarian\b", r"\bshakahaar\b", r"\bshakahari\b"]
_VEG_DEVANAGARI = ["व्हेज", "वेज", "शाकाहारी"]
_NONVEG_PATTERNS = [r"\bnon.?veg\b", r"\bchicken\b", r"\bmutton\b", r"\bfish\b", r"\begg\b"]
_NONVEG_DEVANAGARI = ["नॉन व्हेज", "नॉनवेज", "चिकन", "मटन", "अंडा"]


def _flag(text: str, patterns: list[str]) -> bool:
    t = text.lower()
    return any(re.search(p, t) for p in patterns)


def _fuzzy_match_phrase(text: str, targets: list[str], threshold: int = 80) -> bool:
    """Use rapidfuzz + phonetic normalization on short Latin phrases."""
    norm = _phonetic_normalize(text)
    if not norm or len(norm.split()) > 4:
        return False
    norm_targets = [_phonetic_normalize(t) for t in targets]
    if len(norm) <= 3:  # "hi" scores 80 against "nhi"
        return norm in norm_targets
    match = process.extractOne(norm, norm_targets, scorer=fuzz.token_sort_ratio)
    return bool(match and match[1] >= threshold)


def _is_confirm(text: str) -> bool:
    t = text.strip()
    if _flag(t, _CONFIRM_PATTERNS):
        return True
    if any(_has_devanagari_word(t, phrase) for phrase in _CONFIRM_DEVANAGARI):
        return True
    return _fuzzy_match_phrase(t, _CONFIRM_COLLOQUIAL, threshold=80)


def _is_cancel(text: str) -> bool:
    t = text.strip()
    if _flag(t, _CANCEL_PATTERNS):
        return True
    if any(_has_devanagari_word(t, phrase) for phrase in _CANCEL_DEVANAGARI):
        return True
    return _fuzzy_match_phrase(t, _CANCEL_COLLOQUIAL, threshold=80)


def _is_weak_confirm(text: str) -> bool:
    """A bare "okay"/"sure" is not enough to place an order."""
    words = re.findall(r"\w+", text.lower())
    return bool(words) and set(words) <= {"ok", "okay", "sure", "fine", "alright", "hmm"}


# ── Rule-based fallback ────────────────────────────────────────────────────────

_KNOWN_DISHES = [
    "butter chicken", "dal makhani", "paneer tikka", "chicken biryani",
    "garlic naan", "plain roti",
    "masala dosa", "idli sambar", "medu vada", "uttapam", "filter coffee",
    "veg hakka noodles", "chicken manchurian", "spring rolls",
    "schezwan fried rice", "hot and sour soup",
    "margherita pizza", "pepperoni pizza", "pasta arrabbiata",
    "garlic bread", "tiramisu",
    "egg frankie", "paneer frankie", "chicken kathi roll", "aloo tikki wrap",
    "gujarati thali", "dhokla", "khandvi", "undhiyu", "shrikhand",
    "classic veg burger", "chicken burger", "french fries",
    "chicken wings", "milkshake",
    "hyderabadi dum biryani", "veg biryani", "mutton biryani", "raita", "haleem",
    "chicken fry", "chicken fried rice", "paneer crispy", "dal khichdi",
]

# Devanagari → English dish name aliases (Hindi + Marathi)
_DISH_ALIASES: dict[str, str] = {
    "पनीर टिक्का": "paneer tikka",
    "पनीर फ्रैंकी": "paneer frankie",
    "पनीर फ्रेंकी": "paneer frankie",
    "पनीर": "paneer",
    "व्हेज बिर्याणी": "veg biryani",
    "वेज बिर्याणी": "veg biryani",
    "वेज बिरयानी": "veg biryani",
    "चिकन बिरयानी": "chicken biryani",
    "चिकन बिर्याणी": "chicken biryani",
    "मटन बिरयानी": "mutton biryani",
    "मटण बिर्याणी": "mutton biryani",
    "बिर्याणी": "veg biryani",
    "बिरयानी": "veg biryani",
    "बटर चिकन": "butter chicken",
    "दाल मखनी": "dal makhani",
    "मसाला डोसा": "masala dosa",
    "डोसा": "masala dosa",
    "इडली सांभर": "idli sambar",
    "इडली": "idli sambar",
    "हक्का नूडल्स": "veg hakka noodles",
    "नूडल्स": "veg hakka noodles",
    "पोळ्या": "plain roti",
    "पोळी": "plain roti",
    "रोटी": "plain roti",
    "नान": "garlic naan",
    "समोसा": "samosa",
    "चहा": "filter coffee",
    "चाय": "filter coffee",
    "रायता": "raita",
    "बर्गर": "classic veg burger",
    "थाळी": "gujarati thali",
    "थाली": "gujarati thali",
    "ढोकळा": "dhokla",
    "ढोकला": "dhokla",
    "फ्रेंच फ्राईज": "french fries",
    "मिल्कशेक": "milkshake",
}


def _extract_dish(text: str) -> Optional[str]:
    # 1. Check Devanagari aliases first (longest match wins)
    dev_matches = [(alias, eng) for alias, eng in _DISH_ALIASES.items() if alias in text]
    if dev_matches:
        best_alias, best_eng = max(dev_matches, key=lambda x: len(x[0]))
        return best_eng

    t = text.lower()
    # 2. Longest exact substring match wins
    matches = [d for d in _KNOWN_DISHES if d in t]
    if matches:
        return max(matches, key=len)

    # 2b. Short / plural English aliases ("rotis" -> "plain roti", "biryani" -> "veg biryani")
    _SHORT_ALIASES = {
        "rotis": "plain roti",
        "roti": "plain roti",
        "naans": "garlic naan",
        "naan": "garlic naan",
        "paneer": "paneer",
        "biryani": "veg biryani",
        "dosa": "masala dosa",
        "idli": "idli sambar",
        "thali": "gujarati thali",
        "samosa": "samosa",
        "tea": "filter coffee",
        "chai": "filter coffee",
        "fries": "french fries",
        "chicken": "chicken",
    }
    for word, canonical in _SHORT_ALIASES.items():
        if re.search(rf"\b{word}\b", t):
            return canonical

    # 3. Phonetic + rapidfuzz fallback for STT typos (e.g. "veg biriyani", "paner tika")
    norm = _phonetic_normalize(text)
    if len(norm) >= 4 and norm not in {"hostel", "home", "office"}:
        norm_dishes = {_phonetic_normalize(d): d for d in _KNOWN_DISHES}
        best = process.extractOne(norm, list(norm_dishes.keys()), scorer=fuzz.WRatio)
        if best and best[1] >= 84:
            return norm_dishes[best[0]]
    return None


def _strip_budget_phrases(text: str) -> str:
    """Remove budget expressions and standalone numbers so budget numbers aren't parsed as qty or dish."""
    t = _normalize_digits(text)
    t = re.sub(
        r'(?:budget|under|below|within|less\s+than|max)[\s:]*(?:rs\.?|₹)?\s*\d+(?:\s*(?:rupees|rs\.?|रुपये|रुपयों|रुपयां))?',
        ' ', t, flags=re.IGNORECASE
    )
    t = re.sub(
        r'(?:rs\.?|₹)?\s*\d+\s*(?:रुपये|रुपयों|रुपयां|रुपयांच्या|रुपयांमध्ये|रुपयांत|रुपयात|rupees|rs\.?|₹)?\s*'
        r'(?:के\s*अंदर|के\s*अन्दर|के\s*नीचे|तक|से\s*कम|च्या\s*आत|च्या\s*खाली|पेक्षा\s*कमी|आत|खाली|मध्ये|में)',
        ' ', t, flags=re.IGNORECASE
    )
    t = re.sub(r'(?:rs\.?|₹)\s*\d+', ' ', t, flags=re.IGNORECASE)
    return re.sub(r'\s+', ' ', t).strip()


def _extract_quantity(text: str) -> Optional[int]:
    """Extract quantity (1..10) from digits, Devanagari digits, or lexicon number words."""
    t = _strip_budget_phrases(text).lower()

    # If this looks like an ordinal selection, don't extract a quantity
    ordinal_words = {"first", "1st", "second", "2nd", "third", "3rd",
                     "pehla", "doosra", "teesra"}
    for ow in ordinal_words:
        if re.search(rf'\b{ow}\b', t):
            return None
    for ow_dev in ("पहिला", "दुसरा", "तिसरा", "पहला", "दूसरा", "तीसरा", "फर्स्ट", "सेकंड", "थर्ड"):
        if _has_devanagari_word(text, ow_dev):
            return None

    m = re.search(r'\b(\d+)\b', t)
    if m:
        v = int(m.group(1))
        if 1 <= v <= 20:
            return v

    # Read number words (1..10) from all language lexicons
    for lex in LEXICONS.values():
        for word, val in lex["numbers"].items():
            if re.search(r'[\u0900-\u097F]', word):
                if _has_devanagari_word(text, word):
                    return val
            elif re.search(rf'\b{re.escape(word)}\b', t):
                return val
    return None


def _has_add_command(text: str) -> bool:
    norm = normalize_text(text)
    for lex in LEXICONS.values():
        for word in lex["add"]:
            if re.search(r'[\u0900-\u097F]', word):
                if _has_devanagari_word(text, word) or word in norm:
                    return True
            elif re.search(rf'\b{re.escape(word)}\b', norm):
                return True
    return False


_ADDRESS_ALIASES: dict[str, list[str]] = {
    "Hostel": ["hostel", "hostal", "hostile", "hosel", "hostle", "होस्टेल", "हॉस्टेल", "वसतिगृह"],
    "Home": ["home", "ghar", "ghari", "घर", "घरी"],
    "Office": ["office", "ofice", "ऑफिस", "आफिस", "कार्यालय"],
}


def _extract_address(text: str, current_address: Optional[str] = None) -> Optional[str]:
    t = text.strip()
    lower = t.lower()

    # "same as before", "the same address", "पहिला", "वही वाला"
    if current_address and (
        re.search(r'\b(same\s+as\s+before|the\s+same\s+address|same\s+address)\b', lower)
        or any(p in t for p in ("वही वाला", "पहिलाच"))
    ):
        return current_address

    # Explicit address trigger phrases and structural patterns
    triggers = [
        r"deliver\s+to\s+(.+)",
        r"address\s+is\s+(.+)",
        r"send\s+to\s+(.+)",
        r"(?:flat|house|room|plot|no\.?)\s*\d+.{5,}",
        r"\d{6}",          # 6-digit pincode present
        r"(?:sector|phase|nagar|colony|society|road|street|lane|marg|park|chowk|circle).{2,}",
    ]
    for pattern in triggers:
        m = re.search(pattern, t, re.IGNORECASE)
        if m:
            if m.lastindex and pattern.startswith(("deliver", "address", "send")):
                captured = m.group(1).strip()
                if captured:
                    # Check if captured part matches a saved alias (e.g. "deliver to hostile")
                    alias_hit = _extract_address(captured, current_address=current_address)
                    return alias_hit or (captured if len(captured) >= 4 else t)
            return t if len(t) > 4 else None

    # Exact & Devanagari alias check
    for label, aliases in _ADDRESS_ALIASES.items():
        for alias in aliases:
            if re.search(r'[\u0900-\u097F]', alias):
                if _has_devanagari_word(t, alias):
                    return label
            elif re.search(rf'\b{re.escape(alias)}\b', lower):
                return label

    # Fuzzy Levenshtein against saved address labels & aliases
    # (require <= 1 for short 4-char words like "home" so "have" doesn't match "home", and <= 2 for 5+ chars)
    _NON_ADDRESS_WORDS = {
        "have", "hava", "havi", "make", "some", "more", "none", "meal", "food",
        "want", "need", "like", "give", "good", "best", "fast", "time", "with",
    }
    tokens = [re.sub(r'[^\w\u0900-\u097F]', '', w) for w in lower.split()]
    for tok in tokens:
        if len(tok) < 4 or tok in _NON_ADDRESS_WORDS:
            continue
        for label, aliases in _ADDRESS_ALIASES.items():
            for alias in aliases:
                if len(alias) < 4:
                    continue
                max_dist = 1 if min(len(tok), len(alias)) <= 4 else 2
                if Levenshtein.distance(tok, alias.lower()) <= max_dist:
                    return label

    return None


def _looks_like_address(text: str, context: ConversationContext) -> bool:
    """Fix 3: Only accept addresses from known saved labels/aliases or explicit triggers."""
    return False


def _extract_budget(text: str) -> Optional[float]:
    t = _normalize_digits(text)
    # English: "under 200", "within ₹200", "less than 300", "budget 100", "max 250"
    m = re.search(r'(?:budget|under|below|within|less\s+than|max)[\s:]*(?:rs\.?|₹)?\s*(\d+)', t, re.IGNORECASE)
    if m:
        return float(m.group(1))
    # Hindi & Marathi post-positional: "150 के अंदर", "200 रुपयांच्या आत", "₹200 च्या आत", "150 में"
    m = re.search(
        r'(?:rs\.?|₹)?\s*(\d+)\s*(?:रुपये|रुपयों|रुपयां|रुपयांच्या|रुपयांमध्ये|रुपयांत|रुपयात|rupees|rs\.?|₹)?\s*'
        r'(?:के\s*अंदर|के\s*अन्दर|के\s*नीचे|तक|से\s*कम|च्या\s*आत|च्या\s*खाली|पेक्षा\s*कमी|आत|खाली|मध्ये|में)',
        t, re.IGNORECASE,
    )
    if m:
        return float(m.group(1))
    # Hindi prefix: "अंदर 150", "बजट 150"
    m = re.search(r'(?:अंदर|अन्दर|से\s*कम|बजट)\s*(?:rs\.?|₹)?\s*(\d+)', t)
    if m:
        return float(m.group(1))
    # Transliterated Hindi: "150 ke andar", "150 se kam"
    m = re.search(r'(\d+)\s*(?:ke\s+andar|se\s+kam|rupaye\s+mein|mein)', t, re.IGNORECASE)
    if m:
        return float(m.group(1))
    # Currency symbol: "₹200", "Rs.150"
    m = re.search(r'(?:rs\.?|₹)\s*(\d+)', t, re.IGNORECASE)
    if m:
        return float(m.group(1))
    return None


def _extract_result_index(text: str) -> Optional[int]:
    norm = normalize_text(text)
    t = _normalize_digits(text).lower().strip()
    # Check lexicon ordinals across all languages (including transliterated "सेकंड", "फर्स्ट", "थर्ड")
    for lex in LEXICONS.values():
        for word, idx in sorted(lex["ordinals"].items(), key=lambda x: len(x[0]), reverse=True):
            if re.search(r'[\u0900-\u097F]', word):
                if _has_devanagari_word(text, word) or word in norm:
                    return idx
            elif re.search(rf'\b{re.escape(word)}\b', t):
                return idx
    # "option 2", "result 3", "number 2", or bare "1" / "2" / "3"
    m = re.search(r'(?:option|result|number|no\.?)\s*(\d)', t)
    if m:
        v = int(m.group(1)) - 1
        if 0 <= v <= 2:
            return v
    if re.fullmatch(r'[123]', t):
        return int(t) - 1
    return None


def _rule_based_extract(text: str, context: ConversationContext) -> IntentResult:
    t = text.strip()
    norm = normalize_text(t)
    result = IntentResult(
        debug_note="rule-based fallback",
        detected_language=_detect_language(t),
    )

    # --- Cancellation (highest priority) ---
    if _is_cancel(t):
        result.intent = "cancel"
        result.is_cancellation = True
        return result

    # --- "more options" / "other options" while options are shown ---
    if (
        re.search(r'\b(?:more|other|another|all|show)\s+opt\w*', t, re.I)
        or re.search(r'\b(?:aur|dusre|doosre)\s+(?:options?|dikhao|batao)\b', t.lower())
        or any(p in t for p in ("इतर पर्याय", "दुसरे पर्याय", "और विकल्प", "दूसरे विकल्प"))
    ):
        result.intent = "list_options"
        return result

    # --- Explicit confirmation / checkout phrases (including transliterated Devanagari) ---
    _EXPLICIT_CONFIRM = [
        r'\bconfirm(?:\s+order)?\b',
        r'\bplace\s+order\b',
        r'\bcheckout\b',
    ]
    lex_confirm_phrases = [
        p
        for lex in LEXICONS.values()
        for p in (lex["confirmOrder"] + lex["checkout"])
    ]
    if _flag(t, _EXPLICIT_CONFIRM) or any(p in norm for p in lex_confirm_phrases):
        result.intent = "confirm_order"
        return result

    # --- Confirmation ("yes", "हाँ", "होय", "येस", "ओके", "han") ---
    lex_yes = [w for lex in LEXICONS.values() for w in lex["yes"] if re.search(r'[\u0900-\u097F]', w)]
    is_dev_yes = any(_has_devanagari_word(t, w) for w in lex_yes)
    if context.pending_confirmation and (_is_confirm(t) or is_dev_yes):
        result.intent = "confirm_order"
        result.is_confirmation = True
        return result
    if _is_confirm(t) or is_dev_yes:
        result.is_confirmation = True

    # --- Allergy mention ---
    if _flag(t, _ALLERGY_PATTERNS):
        result.allergy_mentioned = True
        result.debug_note += " | allergy detected"

    # --- Undo / Read cart / Order status / Remove item / Vague query ---
    lower = t.lower()
    if re.search(r'\b(undo|revert|wapas)\b', lower) or "मागे जा" in t:
        result.intent = "undo"
        return result

    if re.search(r"\b(what'?s|what\s+is|show|read)\b.*\b(cart|order)\b", lower) or "कार्ट में क्या" in t:
        result.intent = "read_cart"
        return result

    if re.search(r"\b(where'?s|where\s+is|track)\b.*\border\b|\border\s+status\b", lower):
        result.intent = "order_status"
        return result

    m_rem_one = re.search(r'\b(?:remove|drop|minus)\s+(?:one|1)\b(?:\s+of\b)?\s*(.*)', lower)
    if m_rem_one or "एक कम" in t or "एक हटाओ" in t:
        rem_target = (
            (_extract_dish(m_rem_one.group(1)) or m_rem_one.group(1).strip())
            if m_rem_one
            else (_extract_dish(t) or "")
        )
        result.intent = "remove_one"
        result.remove_dish = rem_target
        result.delta_quantity = -1
        return result

    m_rem = re.search(r'\b(?:forget|remove|delete|drop)\s+(?:the\s+)?(.+)', lower)
    if m_rem or "हटाओ" in t or "काढून टाक" in t:
        rem_text = m_rem.group(1) if m_rem else t
        rem_dish = _extract_dish(rem_text) or rem_text.strip()
        result.intent = "remove_item"
        result.remove_dish = rem_dish
        return result

    # --- Relative quantity adjustments ("add one more", "double it", "एक और", "आणखी एक", "३ कर") ---
    if re.search(r'\bdouble\s+it\b', lower):
        result.intent = "double_qty"
        return result

    if re.search(r'\b(?:add\s+)?(?:one\s+more|another)\b', lower) or any(
        p in t for p in ("एक और", "आणखी एक", "अजून एक")
    ):
        result.intent = "add_more"
        result.delta_quantity = 1
        result.dish_name = _extract_dish(t)
        return result

    if "दो और" in t or re.search(r'\b(?:add\s+)?(?:two|2)\s+more\b', lower):
        result.intent = "add_more"
        result.delta_quantity = 2
        result.dish_name = _extract_dish(t)
        return result

    m_make = re.search(r'\b(?:make\s+it|change\s+to|set\s+to)\s+(\d+|one|two|three|four|five)\b', lower)
    if m_make or re.search(r'^[\s]*([०-९\d]+)\s*कर\s*$', _normalize_digits(t)):
        qty_val = _extract_quantity(t)
        if qty_val is not None:
            result.intent = "set_quantity"
            result.quantity = qty_val
            return result

    # --- Sort preference ---
    if re.search(r'\b(fastest|quickest|soonest|jaldi|fast)\b', lower):
        result.sort_by = "fastest"
    elif re.search(r'\b(best\s+rated|highest\s+rated|top\s+rated|best\s+rating)\b', lower):
        result.sort_by = "rating"
    elif re.search(r'\b(cheapest|lowest\s+price|sasta)\b', lower):
        result.sort_by = "cheapest"

    # --- Vague query disambiguation (only when no specific dish is found) ---
    if not _extract_dish(t):
        _VAGUE_PROMPTS = [
            (r'\b(light|healthy|soup|salad|khichdi)\b', "Looking for something light? Try soup, salad, or raita — or tell me a dish name!"),
            (r'\b(breakfast|nashta|morning)\b', "Want breakfast? Masala dosa, idli sambar, or dhokla are popular right now. Which one?"),
            (r'\b(snack|snacks|evening|quick\s+bite)\b', "In the mood for snacks? Paneer frankie, dhokla, or french fries?"),
            (r'\b(sweet|dessert|meetha)\b', "Craving something sweet? Shrikhand or tiramisu?"),
        ]
        for pat, prompt in _VAGUE_PROMPTS:
            if re.search(pat, lower):
                result.intent = "vague_query"
                result.vague_suggestion = prompt
                return result

    # --- Group order detection ---
    member_matches = list(_MEMBER_RE.finditer(t))
    is_group = _flag(t, _GROUP_PATTERNS) or len(member_matches) >= 2

    if is_group:
        result.intent = "group_order"
        members = []
        for m in member_matches:
            name = m.group(1).strip().title()
            dish = _extract_dish(m.group(2))
            members.append({
                "person_name": name,
                "dish_name": dish,
                "quantity": 1,
                "budget_rupees": None,
            })
        if members:
            result.group_members = members
        return result

    # --- Slots ---
    dish_source = _strip_budget_phrases(t)
    result.dish_name = _extract_dish(dish_source)
    result.result_index = _extract_result_index(t)
    # Only extract quantity if not a bare "1"/"2"/"3" or "number 2" selection;
    # still supports "second one, two of them" via word numbers ("two").
    if result.result_index is not None and re.search(r'\b(one|two|three|four|five)\b', t.lower()):
        m_qty_word = re.search(r'\b(two|three|four|five)\b', t.lower())
        word_vals = {"two": 2, "three": 3, "four": 4, "five": 5}
        result.quantity = word_vals[m_qty_word.group(1)] if m_qty_word else None
    elif result.result_index is None:
        result.quantity = _extract_quantity(t)
    result.address = _extract_address(t, current_address=context.current_address)
    result.budget_rupees = _extract_budget(t)

    # Fallback: if we have a dish but no address yet, treat this input as an address
    if result.address is None and _looks_like_address(t, context):
        result.address = t.strip()

    # Note: veg dish words ("veg biryani", "व्हेज", "वेज", "पनीर") enforce veg filter when not non-veg
    if _flag(t, _VEG_PATTERNS) or any(w in t for w in _VEG_DEVANAGARI) or (
        result.dish_name and ("veg" in result.dish_name or result.dish_name == "paneer")
    ):
        result.prefer_veg = True
    elif (_flag(t, _NONVEG_PATTERNS) or any(w in t for w in _NONVEG_DEVANAGARI)) and not result.dish_name:
        result.prefer_veg = False

    for pattern, level in _SPICE_MAP.items():
        if re.search(pattern, t.lower()):
            result.max_spice = level
            break

    # --- Intent classification ---
    if result.result_index is not None and (
        not result.dish_name or result.dish_name == context.current_dish
    ):
        result.intent = "select_result"
    elif result.dish_name and _has_add_command(t) and not result.budget_rupees:
        result.intent = "add_to_cart"
    elif result.dish_name and result.address:
        result.intent = "search"
    elif result.dish_name:
        result.intent = "search"
    elif result.address:
        result.intent = "set_address"
    elif result.quantity and context.current_dish:
        result.intent = "set_quantity"
    elif result.sort_by and context.current_dish:
        result.intent = "search"
    elif re.search(
        r'\b(sorry|thank\s+you|thanks|i\s+am\s+mean|what\s+would\s+you\s+like)\b',
        t,
        re.IGNORECASE,
    ):
        result.intent = "chitchat"
    elif re.search(r'\b(hi|hello|hey|namaste|namaskar)\b', t, re.IGNORECASE) or any(
        _has_devanagari_word(t, g) for g in ("नमस्ते", "नमस्कार", "हाय", "हेलो")
    ):
        result.intent = "greeting"
    else:
        # Option 2: offline multilingual FastEmbed semantic fallback (keyless)
        if not getattr(context, "search_results", None):
            from app.agent.semantic_nlu import predict_semantic_intent

            sem = predict_semantic_intent(t)
            if sem is not None:
                sem_intent, sem_score = sem
                result.intent = sem_intent
                result.confidence = round(sem_score, 2)
                result.debug_note = "fastembed_semantic_fallback"
                if sem_intent == "vague_query":
                    result.vague_suggestion = "Try: soup, salad, khichdi, masala dosa, or idli sambar."
                return result
        result.intent = "unknown"

    return result


# ── LLM-backed extraction ──────────────────────────────────────────────────────

_SYSTEM_PROMPT = """You are MealMate AI, a voice-first food ordering assistant for India.
Extract structured intent from the user message. Users speak or type in English, Hindi (Devanagari or Hinglish), or Marathi (Devanagari or Marathlish).

Return ONLY valid JSON with these fields (use null if not mentioned):
{
  "intent": "search|add_to_cart|add_more|double_qty|remove_item|remove_one|undo|read_cart|confirm_order|cancel|set_address|select_result|list_options|order_status|vague_query|group_order|greeting|chitchat|unknown",
  "dish_name": "string in English or null",
  "quantity": integer or null,
  "delta_quantity": integer or null,
  "remove_dish": "string in English or null",
  "address": "Hostel|Home|Office or null",
  "result_index": 0-based integer or null,
  "prefer_veg": true/false/null,
  "max_spice": "mild|medium|hot|very_hot or null",
  "budget_rupees": number or null,
  "person_name": "string or null",
  "group_members": [{"person_name": "string", "dish_name": "string or null", "quantity": integer, "budget_rupees": number or null}] or null,
  "is_confirmation": true/false,
  "is_cancellation": true/false,
  "allergy_mentioned": true/false,
  "confidence": 0.0-1.0
}

Multilingual & context rules:
- Translate dish_name to English (e.g. "पनीर" -> "paneer", "बिर्याणी"/"बिरयानी" -> "biryani", "मसाला डोसा" -> "masala dosa", "रोटी"/"पोळी" -> "roti").
- "veg" / "व्हेज" / "वेज" / "शाकाहारी" -> prefer_veg: true.
- Budget patterns: "150 के अंदर", "200 च्या आत", "under 200", "200 me" -> budget_rupees.
- "add 4 biryani" / "चार बिरयानी ऐड कीजिए" / "दोन बिर्याणी जोडा" -> intent: "add_to_cart", dish_name: "biryani", quantity: 4 (or 2).
- "one more" / "एक और" / "आणखी एक" -> intent: "add_more", delta_quantity: 1.
- "second one" / "doosra" / "दुसरा" / "option 2" -> intent: "select_result", result_index: 1.
- "more options" / "other options" / "show more" / "aur dikhao" / "इतर पर्याय" -> intent: "list_options" (NEVER select_result or add_to_cart).
- Confirmations ("yes", "haan", "होय", "हो", "ऑर्डर कन्फर्म करा", "confirm order", "checkout") -> is_confirmation: true (and intent: "confirm_order" if ordering/checkout).
- Cancellations ("cancel", "stop", "ruko", "थांबा", "नको", "नाही") -> is_cancellation: true.
- Only set address to "Hostel", "Home", or "Office" when clearly stated; never copy food phrases into address.
- Use the provided Session Context (pending_question, cart, search_results) to disambiguate short replies like "yes", "hostel", "office", "first".
"""


def _build_llm_context_note(context: ConversationContext) -> str:
    pq = getattr(context, "pending_question", None)
    cart = getattr(context, "cart", None) or []
    results = getattr(context, "search_results", None) or []
    addr = getattr(context, "current_address", None)
    cart_str = ", ".join(f"{c.get('quantity', 1)}x {c.get('dish_name', '')}" for c in cart[:4]) or "empty"
    res_str = ", ".join(f"{i+1}. {r.get('dish', '')} ({r.get('restaurant', '')})" for i, r in enumerate(results[:3])) or "none"
    return (
        f"[Session Context] current_address={addr!r}, pending_question={pq!r}, "
        f"cart=[{cart_str}], shown_options=[{res_str}]"
    )


def _llm_extract(text: str, context: ConversationContext, provider_override: Optional[str] = None) -> IntentResult:
    """Call the configured LLM provider and parse a structured IntentResult.

    Falls back to rule-based extraction on any error.
    Supported providers: groq | openai | anthropic | gemini | sarvam
    """
    ctx_note = _build_llm_context_note(context)
    messages = [{"role": "system", "content": _SYSTEM_PROMPT}]
    for turn in (getattr(context, "turn_history", None) or [])[-6:]:
        messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": f"{ctx_note}\nUser: {text}"})

    provider = (provider_override or settings.llm_provider).lower()

    try:
        raw: str = ""

        if provider == "groq":
            import httpx

            if not settings.groq_api_key:
                raise ValueError("GROQ_API_KEY is not configured")
            resp = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.groq_model,
                    "messages": messages,
                    "response_format": {"type": "json_object"},
                    "temperature": 0.0,
                    "max_tokens": 400,
                },
                timeout=12.0,
            )
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"] or ""

        elif provider == "sarvam":
            from sarvamai import SarvamAI

            if not settings.sarvam_api_key:
                raise ValueError("SARVAM_API_KEY is not configured")
            client = SarvamAI(api_subscription_key=settings.sarvam_api_key)
            resp = client.chat.completions(
                model="sarvam-105b-conversations",
                messages=messages,
                temperature=0.0,
                max_tokens=400,
            )
            raw = resp.choices[0].message.content or ""

        elif provider == "openai":
            from langchain_openai import ChatOpenAI
            from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
            llm = ChatOpenAI(model="gpt-4o-mini", temperature=0, api_key=settings.openai_api_key)
            lc = [SystemMessage(content=m["content"]) if m["role"] == "system"
                  else HumanMessage(content=m["content"]) if m["role"] == "user"
                  else AIMessage(content=m["content"]) for m in messages]
            raw = llm.invoke(lc).content

        elif provider == "anthropic":
            from langchain_anthropic import ChatAnthropic
            from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
            llm = ChatAnthropic(model="claude-3-haiku-20240307", temperature=0, api_key=settings.anthropic_api_key)
            lc = [SystemMessage(content=m["content"]) if m["role"] == "system"
                  else HumanMessage(content=m["content"]) if m["role"] == "user"
                  else AIMessage(content=m["content"]) for m in messages]
            raw = llm.invoke(lc).content

        elif provider == "gemini":
            import os
            from langchain_google_genai import ChatGoogleGenerativeAI
            from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
            llm = ChatGoogleGenerativeAI(model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"), temperature=0, google_api_key=settings.gemini_api_key)
            lc = [SystemMessage(content=m["content"]) if m["role"] == "system"
                  else HumanMessage(content=m["content"]) if m["role"] == "user"
                  else AIMessage(content=m["content"]) for m in messages]
            raw = llm.invoke(lc).content

        else:
            raise ValueError(f"Unknown LLM provider: {provider!r}")

        raw = re.sub(r"^```(?:json)?\s*", "", raw.strip())
        raw = re.sub(r"\s*```$", "", raw.strip())
        data = json.loads(raw)

        spice_val = data.get("max_spice")
        platform_val = data.get("platform_preference")

        raw_addr = data.get("address")
        extracted_addr = _extract_address(raw_addr, current_address=getattr(context, "current_address", None)) if raw_addr else None
        parsed_intent = data.get("intent", "unknown")
        if re.search(r'\b(?:more|other|another|all|show)\s+opt\w*', text, re.I):
            parsed_intent = "list_options"
        if extracted_addr is None and _looks_like_address(text, context):
            extracted_addr = text.strip()
            if parsed_intent == "unknown":
                parsed_intent = "set_address"

        # Enforce explicit confirmation rule across all supported languages
        norm_text = _phonetic_normalize(text)
        lex_confirm_phrases = [
            p for lex in LEXICONS.values() for p in (lex["confirmOrder"] + lex["checkout"])
        ]
        explicit_phrase = bool(re.search(r"\b(confirm(?:\s+order)?|place\s+order|checkout)\b", text, re.I)) or any(
            p in norm_text or p in text for p in lex_confirm_phrases
        )
        safe_is_confirm = bool(data.get("is_confirmation", False)) and (_is_confirm(text) or explicit_phrase)
        if parsed_intent == "confirm_order" and not (_is_confirm(text) or explicit_phrase):
            parsed_intent = "unknown"
            safe_is_confirm = False

        budget_val = data.get("budget_rupees")
        if budget_val is None:
            budget_val = _extract_budget(text)

        return IntentResult(
            intent=parsed_intent,
            dish_name=data.get("dish_name"),
            quantity=data.get("quantity"),
            delta_quantity=data.get("delta_quantity"),
            remove_dish=data.get("remove_dish"),
            address=extracted_addr,
            result_index=data.get("result_index"),
            platform_preference=Platform(platform_val) if platform_val else None,
            prefer_veg=data.get("prefer_veg"),
            max_spice=SpiceLevel(spice_val) if spice_val else None,
            budget_rupees=budget_val,
            person_name=data.get("person_name"),
            group_members=data.get("group_members") or [],
            is_confirmation=safe_is_confirm,
            is_cancellation=bool(data.get("is_cancellation", False)),
            allergy_mentioned=bool(data.get("allergy_mentioned", False)),
            confidence=float(data.get("confidence", 1.0)),
            detected_language=_detect_language(text),
            debug_note=f"llm:{provider}",
        )

    except Exception as e:
        fallback = _rule_based_extract(text, context)
        fallback.debug_note = f"llm_failed({e})|rule_fallback"
        fallback.confidence = 0.5
        return fallback


def _resolve_llm_provider() -> str:
    provider = (settings.llm_provider or "auto").lower().strip()
    if provider == "auto":
        if settings.groq_api_key:
            return "groq"
        return "none"
    return provider


def extract_intent(text: str, context: ConversationContext) -> IntentResult:
    """
    Extract intent and slots from a user utterance.

    Uses Groq (when GROQ_API_KEY is set or LLM_PROVIDER=groq) or the configured
    LLM provider; falls back to rule-based + FastEmbed semantic extraction when
    LLM_PROVIDER=none, no key is set, or the API call fails.
    """
    provider = _resolve_llm_provider()
    if provider == "none" or not provider:
        return _rule_based_extract(text, context)
    return _llm_extract(text, context, provider_override=provider)


def verbalize_search_reply(
    dish: str,
    results: list[dict],
    lang: str,
    fallback_text: str,
) -> str:
    """Turn verified search results into natural human speech via Groq/Sarvam, else fallback_text."""
    if not results:
        return fallback_text
    provider = _resolve_llm_provider()
    if provider in ("none", ""):
        return fallback_text

    top = results[0]
    expected_total = str(round(top["grand_total"]))
    facts = [
        {
            "rank": i + 1,
            "restaurant": r["restaurant"],
            "dish": r["dish"],
            "total_rupees": round(r["grand_total"]),
            "eta_minutes": r["delivery_time_minutes"],
            "rating": r["rating"],
        }
        for i, r in enumerate(results[:3])
    ]
    lang_label = {"hi-IN": "Hindi (Devanagari)", "mr-IN": "Marathi (Devanagari)"}.get(lang, "English")
    sys_msg = (
        f"You are MealMate, a warm, natural Indian food-ordering voice assistant. "
        f"Reply in {lang_label} in 1 to 2 short spoken sentences with NO emojis, NO markdown, and NO bullet lists. "
        f"Mention the top Swiggy (simulated) option's restaurant, total price including all delivery/tax fees, and ETA, "
        f"and ask if they want to add it (or pick from the other options already on their screen if there are more). "
        f"Never invent or change any price, restaurant name, or ETA from the provided JSON."
    )
    user_msg = f"Dish requested: {dish}\nVerified options JSON: {json.dumps(facts, ensure_ascii=False)}"
    messages = [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_msg}]

    try:
        raw = ""
        if provider == "groq":
            import httpx

            if not settings.groq_api_key:
                return fallback_text
            resp = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.groq_model,
                    "messages": messages,
                    "temperature": 0.4,
                    "max_tokens": 160,
                },
                timeout=8.0,
            )
            resp.raise_for_status()
            raw = (resp.json()["choices"][0]["message"]["content"] or "").strip()
        elif provider == "sarvam":
            from sarvamai import SarvamAI

            if not settings.sarvam_api_key:
                return fallback_text
            client = SarvamAI(api_subscription_key=settings.sarvam_api_key)
            resp = client.chat.completions(
                model="sarvam-105b-conversations",
                messages=messages,
                temperature=0.4,
                max_tokens=160,
            )
            raw = (resp.choices[0].message.content or "").strip()
        else:
            return fallback_text

        # Grounding guard: must keep the verified total price and stay concise
        if raw and expected_total in raw and len(raw) <= 450:
            return raw
    except Exception:
        pass
    return fallback_text


def extract_invite_code(text: str) -> Optional[str]:
    """Extract an exact 6-character alphanumeric Dabba squad invite code, or None."""
    if not text:
        return None
    m_after = re.search(r"(?:code|squad|group|कोड)\s*[:#-]?\s*([A-Za-z0-9]+)", text, re.IGNORECASE)
    if m_after:
        tok = m_after.group(1).strip()
        return tok.upper() if len(tok) == 6 and tok.isalnum() else None
    for tok in re.findall(r"\b[A-Za-z0-9]{6}\b", text):
        if any(ch.isdigit() for ch in tok):
            return tok.upper()
    return None


def match_drop_point(text: str, drop_points: list[dict]) -> Optional[dict]:
    """Fuzzy-match a campus drop point by label in the user's zone (rejects free text)."""
    if not text or not drop_points:
        return None
    q = _normalize_digits(text).strip().lower()
    # 1. Exact or substring label match
    for dp in drop_points:
        lbl = (dp.get("label") or "").strip().lower()
        if lbl and (lbl == q or lbl in q):
            return dp
    # 2. Fuzzy match on label tokens
    best_dp = None
    best_score = 0.0
    for dp in drop_points:
        lbl = (dp.get("label") or "").strip().lower()
        if not lbl:
            continue
        score = fuzz.partial_ratio(lbl, q)
        if score >= 80 and score > best_score:
            best_score = score
            best_dp = dp
    return best_dp


def extract_vote_item(text: str) -> Optional[str]:
    """Extract a normalized menu item key from a vote_menu utterance."""
    if not text:
        return None
    aliases = [
        ("rajma chawal", "rajma_chawal"),
        ("rajma", "rajma_chawal"),
        ("राजमा", "rajma_chawal"),
        ("paneer bhurji", "paneer_bhurji"),
        ("पनीर भुर्जी", "paneer_bhurji"),
        ("chole bhature", "chole_bhature"),
        ("छोले भटूरे", "chole_bhature"),
        ("dal makhani", "dal_makhani"),
        ("दाल मखनी", "dal_makhani"),
        ("aloo paratha", "aloo_paratha"),
        ("आलू पराठा", "aloo_paratha"),
        ("kadai paneer", "kadai_paneer"),
        ("कढ़ाई पनीर", "kadai_paneer"),
        ("palak paneer", "palak_paneer"),
        ("पालक पनीर", "palak_paneer"),
        ("veg pulao", "veg_pulao"),
        ("पुलाव", "veg_pulao"),
        ("dal rice", "dal_rice"),
        ("दाल भात", "dal_rice"),
    ]
    low = text.lower()
    for phrase, key in aliases:
        if phrase in low or phrase in text:
            return key
    return None


def extract_slots(
    user_query: str,
    intent: str,
    context: ConversationContext,
) -> IntentResult:
    """Extract and validate slots for a known intent discovered by SemanticRouter.

    Uses Groq/LLM for slot extraction when configured (intent is already fixed),
    and enforces deterministic lexicon safety checks for quantities (1-10),
    known addresses, ordinals (1st-5th), and confirmations/cancellations.
    """
    t = (user_query or "").strip()
    qty = _extract_quantity(t)
    if qty is not None:
        qty = max(1, min(10, qty))
    addr = _extract_address(t, current_address=getattr(context, "current_address", None))
    ord_idx = _extract_result_index(t)
    is_veg = _flag(t, _VEG_PATTERNS) or any(_has_devanagari_word(t, w) for w in _VEG_DEVANAGARI)
    is_nonveg = _flag(t, _NONVEG_PATTERNS) or any(_has_devanagari_word(t, w) for w in _NONVEG_DEVANAGARI)
    veg: Optional[bool] = True if (is_veg and not is_nonveg) else (False if is_nonveg else None)
    spice = None
    budget = _extract_budget(t)
    dish = _extract_dish(t)

    result = IntentResult(
        intent=intent,
        dish_name=dish,
        quantity=qty,
        delta_quantity=qty if intent in ("add_more", "remove_one") else None,
        remove_dish=dish if intent in ("remove_item", "remove_one") else None,
        address=addr,
        result_index=ord_idx,
        prefer_veg=veg,
        max_spice=spice,
        budget_rupees=budget,
        invite_code=extract_invite_code(t) if intent == "join_squad" else None,
        vote_item_key=extract_vote_item(t) if intent == "vote_menu" else None,
        is_confirmation=(intent == "confirm_order" or _is_confirm(t)),
        is_cancellation=(intent == "cancel" or _is_cancel(t)),
        allergy_mentioned=_flag(t, _ALLERGY_PATTERNS),
        confidence=1.0,
        detected_language=_detect_language(t),
        debug_note="semantic_router+deterministic_slots",
    )

    provider = _resolve_llm_provider()
    if provider == "groq" and settings.groq_api_key and intent in ("search", "add_to_cart", "remove_item", "add_more"):
        try:
            import httpx

            ctx_note = _build_llm_context_note(context)
            slot_prompt = (
                f"The user intent is ALREADY known to be '{intent}'. "
                "Extract ONLY JSON slots: dish_name (English or null), quantity (int 1-10 or null), "
                "budget_rupees (number or null), prefer_veg (bool or null), remove_dish (English or null). "
                "Never guess dish_name if not mentioned."
            )
            resp = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.groq_model,
                    "messages": [
                        {"role": "system", "content": slot_prompt},
                        {"role": "user", "content": f"{ctx_note}\nUser: {t}"},
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.0,
                    "max_tokens": 200,
                },
                timeout=8.0,
            )
            resp.raise_for_status()
            data = json.loads(resp.json()["choices"][0]["message"]["content"] or "{}")
            if not result.dish_name and data.get("dish_name"):
                result.dish_name = data["dish_name"]
            if result.quantity is None and isinstance(data.get("quantity"), int):
                result.quantity = max(1, min(10, data["quantity"]))
            if result.budget_rupees is None and data.get("budget_rupees") is not None:
                result.budget_rupees = data["budget_rupees"]
            if result.prefer_veg is None and data.get("prefer_veg") is not None:
                result.prefer_veg = data["prefer_veg"]
            if not result.remove_dish and data.get("remove_dish"):
                result.remove_dish = data["remove_dish"]
            result.debug_note = "semantic_router+groq_slots"
        except Exception:
            pass

    return result
