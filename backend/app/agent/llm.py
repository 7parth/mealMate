"""Replaceable LLM interface for intent extraction.

The public surface is one function:

    extract_intent(text: str, context: ConversationContext) -> IntentResult

When LLM_PROVIDER=none (or the key is absent) the rule-based fallback is used.
It handles enough vocabulary for unit-tested typed flows but will miss complex
mixed-language and colloquial phrasing — add a real provider before the
mixed-language demo.

Supported LLM_PROVIDER values: openai | anthropic | gemini | none
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional

from app.config import settings
from app.db.models import DietType, Platform, SpiceLevel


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

    # Group order: pre-parsed list of members (LLM only)
    group_members: list[dict] = field(default_factory=list)

    # Confirmation signals
    is_confirmation: bool = False        # "yes", "haan order karo", "हो ऑर्डर करा"
    is_cancellation: bool = False        # "cancel", "stop", "ruko", "थांबा"

    # Allergy flag — triggers a safety disclaimer
    allergy_mentioned: bool = False

    # Raw LLM confidence (0–1); rule-based always returns 1.0
    confidence: float = 1.0

    # Human-readable explanation for debugging
    debug_note: str = ""


# ── Confirmation / cancellation vocabulary ─────────────────────────────────────

_CONFIRM_PATTERNS = [
    r"\byes\b",
    r"\bhaan\b.*\border\b",   # "haan order karo"
    r"^haan$",
]
# Devanagari phrases checked separately (re \b doesn't work for Unicode)
_CONFIRM_DEVANAGARI = ["हो ऑर्डर करा", "हो"]

_CANCEL_PATTERNS = [
    r"\bcancel\b",
    r"\bstop\b",
    r"\bruko\b",
    r"\bthamba\b",
    r"\bband\b.*\bkaro\b",
]
# Devanagari cancel words
_CANCEL_DEVANAGARI = ["थांबा"]

_ALLERGY_PATTERNS = [
    r"\ballerg",
    r"\bnut\b.*\ballerg",
    r"\bdairy.free\b",
    r"\bgluten.free\b",
    r"\blactose\b",
]

_ORDINAL_MAP = {
    "first one": 0, "first": 0, "1st": 0, "pehla": 0, "पहिला": 0,
    "second one": 1, "second": 1, "2nd": 1, "doosra": 1, "दुसरा": 1,
    "third one": 2, "third": 2, "3rd": 2, "teesra": 2, "तिसरा": 2,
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

_VEG_PATTERNS = [r"\bveg\b", r"\bvegetarian\b", r"\bshakahaar\b", r"शाकाहारी"]
_NONVEG_PATTERNS = [r"\bnon.?veg\b", r"\bchicken\b", r"\bmutton\b", r"\bfish\b", r"\begg\b", r"चिकन", r"मटन"]


def _flag(text: str, patterns: list[str]) -> bool:
    t = text.lower()
    return any(re.search(p, t) for p in patterns)


def _is_confirm(text: str) -> bool:
    t = text.strip()
    if _flag(t, _CONFIRM_PATTERNS):
        return True
    return any(phrase in t for phrase in _CONFIRM_DEVANAGARI)


def _is_cancel(text: str) -> bool:
    t = text.strip()
    if _flag(t, _CANCEL_PATTERNS):
        return True
    return any(phrase in t for phrase in _CANCEL_DEVANAGARI)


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
]

# Devanagari → English dish name aliases (Hindi + Marathi)
_DISH_ALIASES: dict[str, str] = {
    # Paneer
    "पनीर टिक्का": "paneer tikka",
    "पनीर फ्रैंकी": "paneer frankie",
    "पनीर फ्रेंकी": "paneer frankie",
    "पनीर": "paneer tikka",          # generic "paneer" → paneer tikka
    # Biryani
    "वेज बिर्याणी": "veg biryani",
    "वेज बिरयानी": "veg biryani",
    "चिकन बिरयानी": "chicken biryani",
    "मटन बिरयानी": "mutton biryani",
    "बिर्याणी": "veg biryani",
    "बिरयानी": "veg biryani",
    # Butter chicken / dal
    "बटर चिकन": "butter chicken",
    "दाल मखनी": "dal makhani",
    # Dosa / South Indian
    "मसाला डोसा": "masala dosa",
    "इडली सांभर": "idli sambar",
    "इडली": "idli sambar",
    # Noodles / Chinese
    "हक्का नूडल्स": "veg hakka noodles",
    "नूडल्स": "veg hakka noodles",
    # Roti / Naan
    "रोटी": "plain roti",
    "नान": "garlic naan",
    # Burger
    "बर्गर": "classic veg burger",
    # Thali
    "थाळी": "gujarati thali",
    "थाली": "gujarati thali",
    # Misc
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
    # 2. English known dishes (longest match wins)
    matches = [d for d in _KNOWN_DISHES if d in t]
    if matches:
        return max(matches, key=len)

    # 3. Transliterated Hindi keywords (paneer / biryani etc.)
    _TRANSLIT: dict[str, str] = {
        "paneer": "paneer tikka",
        "biryani": "veg biryani",
        "biriyani": "veg biryani",
        "dosa": "masala dosa",
        "idli": "idli sambar",
        "noodles": "veg hakka noodles",
        "roti": "plain roti",
        "naan": "garlic naan",
        "thali": "gujarati thali",
        "dhokla": "dhokla",
        "burger": "classic veg burger",
    }
    for key, dish in _TRANSLIT.items():
        if re.search(rf'\b{key}\b', t):
            return dish

    return None


def _extract_quantity(text: str) -> Optional[int]:
    # "2 rotis", "two naans", "ek biryani" etc.
    # Deliberately excludes ordinals (first/second/third) which are handled
    # by _extract_result_index.
    num_map = {
        "ek": 1, "एक": 1,
        "do": 2, "दो": 2, "दोन": 2, "dono": 2,
        "teen": 3, "तीन": 3,
        "char": 4, "चार": 4,
        "paanch": 5, "पाच": 5, "पांच": 5, "five": 5,
    }
    t = text.lower()

    # If this looks like an ordinal selection, don't extract a quantity
    ordinal_words = {"first", "1st", "second", "2nd", "third", "3rd",
                     "pehla", "doosra", "teesra"}
    for ow in ordinal_words:
        if re.search(rf'\b{ow}\b', t):
            return None

    # Skip digits that are part of a budget phrase ("150 के अंदर", "under 200", etc.)
    budget_num = re.search(
        r'(\d+)\s*(?:के\s*अंदर|के\s*अन्दर|से\s*कम|रुपये|रुपयांमध्ये|ke\s+andar|se\s+kam)|'
        r'(?:under|within|budget|max|less\s+than|rs\.?|₹)\s*(\d+)',
        text, re.IGNORECASE
    )
    budget_digit = budget_num.group(1) or budget_num.group(2) if budget_num else None

    # Digit — only treat as quantity when paired with a food word or count context
    m = re.search(r'\b(\d+)\b', t)
    if m:
        v = int(m.group(1))
        if 1 <= v <= 20 and str(v) != budget_digit:
            return v
    for word, val in num_map.items():
        if word in text or re.search(rf'\b{word}\b', t):
            return val
    # "one", "two", "three" as standalone words (not ordinals)
    standalone = {"one": 1, "two": 2, "three": 3, "four": 4}
    for word, val in standalone.items():
        if re.search(rf'\b{word}\b', t):
            return val
    return None


def _extract_address(text: str) -> Optional[str]:
    t = text.strip()
    # Trigger phrases and structural patterns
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
            return t if len(t) > 4 else None
    return None


def _looks_like_address(text: str, context: ConversationContext) -> bool:
    """
    When the agent has a dish but no address, treat any input that isn't a
    command, dish name, or ordinal as a likely address.
    This handles bare locality names like "Koregaon Park Pune".
    """
    if not context.current_dish or context.current_address:
        return False
    t = text.strip().lower()
    # Not a command or known dish
    is_command = _is_cancel(t) or _is_confirm(t)
    has_dish = bool(_extract_dish(text))          # pass original for Devanagari
    has_ordinal = _extract_result_index(t) is not None
    has_budget = bool(re.search(
        r'(?:के\s*अंदर|के\s*अन्दर|से\s*कम|रुपये|ke\s+andar|se\s+kam|'
        r'under|within|budget|max|less\s+than|rs\.?|₹)\s*\d+|\d+\s*(?:के\s*अंदर|से\s*कम)',
        text, re.IGNORECASE
    ))
    has_hindi_food_word = bool(re.search(r'(?:चाहिए|खाना|मुझे|मला|हवी|हवा)', text))
    if is_command or has_dish or has_ordinal or has_budget or has_hindi_food_word:
        return False
    # Must be at least 5 chars and look like a place (not just a number)
    return len(t) >= 5 and not t.isdigit()


def _extract_budget(text: str) -> Optional[float]:
    # English: "under 150", "within ₹200", "less than 300", "budget 100", "max 250"
    m = re.search(r'(?:budget|under|within|less\s+than|max)[\s:]*(?:rs\.?|₹)?\s*(\d+)', text, re.IGNORECASE)
    if m:
        return float(m.group(1))

    # Hindi Devanagari: "150 के अंदर", "150 से कम", "150 रुपये में", "150 में"
    # Pattern: digit(s) followed by Hindi budget phrase
    m = re.search(r'(\d+)\s*(?:के\s*अंदर|के\s*अन्दर|से\s*कम|रुपये\s*में|रुपयांमध्ये|रुपयात|मध्ये|में)', text)
    if m:
        return float(m.group(1))

    # Hindi Devanagari: "अंदर 150", "कम से कम 150"
    m = re.search(r'(?:अंदर|अन्दर|से\s*कम|बजट)\s*(?:rs\.?|₹)?\s*(\d+)', text)
    if m:
        return float(m.group(1))

    # Transliterated Hindi: "150 ke andar", "150 se kam"
    m = re.search(r'(\d+)\s*(?:ke\s+andar|se\s+kam|rupaye\s+mein|mein)', text, re.IGNORECASE)
    if m:
        return float(m.group(1))

    # Currency symbol: "₹150", "Rs.150"
    m = re.search(r'(?:rs\.?|₹)\s*(\d+)', text, re.IGNORECASE)
    if m:
        return float(m.group(1))

    return None


def _extract_result_index(text: str) -> Optional[int]:
    t = text.lower().strip()
    # Try longest key first (so "second one" matches before "second")
    for word in sorted(_ORDINAL_MAP.keys(), key=len, reverse=True):
        if re.search(rf'\b{re.escape(word)}\b', t):
            return _ORDINAL_MAP[word]
    # "option 2", "result 3"
    m = re.search(r'(?:option|result|number|no\.?)\s*(\d)', t)
    if m:
        v = int(m.group(1)) - 1
        if 0 <= v <= 2:
            return v
    return None


def _rule_based_extract(text: str, context: ConversationContext) -> IntentResult:
    t = text.strip()
    result = IntentResult(debug_note="rule-based fallback")

    # --- Cancellation (highest priority) ---
    if _is_cancel(t):
        result.intent = "cancel"
        result.is_cancellation = True
        return result

    # --- Explicit confirmation phrases ---
    _EXPLICIT_CONFIRM = [
        r'\bconfirm\s+order\b',
        r'\bplace\s+order\b',
        r'\bcheckout\b',
    ]
    if _flag(t, _EXPLICIT_CONFIRM):
        result.intent = "confirm_order"
        return result

    # --- Confirmation ---
    if context.pending_confirmation and _is_confirm(t):
        result.intent = "confirm_order"
        result.is_confirmation = True
        return result

    # --- Allergy mention ---
    if _flag(t, _ALLERGY_PATTERNS):
        result.allergy_mentioned = True
        result.debug_note += " | allergy detected"

    # --- Group order detection ---
    # Trigger either by explicit phrase OR by detecting ≥2 "Name wants Dish" pairs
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
    result.dish_name = _extract_dish(t)
    result.quantity = _extract_quantity(t)
    result.address = _extract_address(t)
    result.result_index = _extract_result_index(t)
    result.budget_rupees = _extract_budget(t)

    # Fallback: if we have a dish but no address yet, treat this input as an address
    if result.address is None and _looks_like_address(t, context):
        result.address = t.strip()

    if _flag(t, _VEG_PATTERNS):
        result.prefer_veg = True
    elif _flag(t, _NONVEG_PATTERNS) and not result.dish_name:
        result.prefer_veg = False

    for pattern, level in _SPICE_MAP.items():
        if re.search(pattern, t.lower()):
            result.max_spice = level
            break

    # --- Intent classification ---
    if result.result_index is not None and not result.dish_name:
        result.intent = "select_result"
    elif result.dish_name and result.address:
        result.intent = "search"
    elif result.dish_name:
        result.intent = "search"
    elif result.address:
        result.intent = "set_address"
    elif result.quantity and context.current_dish:
        result.intent = "set_quantity"
    elif re.search(r'\b(hi|hello|hey|namaste|namaskar)\b', t, re.IGNORECASE):
        result.intent = "greeting"
    else:
        result.intent = "unknown"

    return result


# ── LLM-backed extraction ──────────────────────────────────────────────────────

_SYSTEM_PROMPT = """You are MealMate AI, a food ordering assistant for Indian users.
Extract structured intent from the user message. Users speak in Hindi, Marathi, or English.

Return ONLY valid JSON with these fields (omit a field if not mentioned):
{
  "intent": "search|add_to_cart|confirm_order|cancel|set_quantity|set_address|select_result|group_order|group_add_member|greeting|unknown",
  "dish_name": "string in English or null",
  "quantity": integer or null,
  "address": "string or null",
  "result_index": 0-based integer or null,
  "prefer_veg": true/false/null,
  "max_spice": "mild|medium|hot|very_hot or null",
  "budget_rupees": number or null,
  "person_name": "string or null",
  "group_members": [{"person_name": "string", "dish_name": "string or null", "quantity": integer, "budget_rupees": number or null}] or null,
  "is_confirmation": true/false,
  "is_cancellation": true/false,
  "allergy_mentioned": true/false,
  "confidence": 0.0–1.0
}

Hindi/Marathi translation hints:
- "पनीर" = paneer → dish_name: "paneer tikka"
- "बिर्याणी" / "बिरयानी" = biryani → dish_name: "veg biryani"
- "के अंदर" / "से कम" / "रुपयांमध्ये" = under/within → budget_rupees
- "मुझे ... चाहिए" / "मला ... हवी/हवा" = "I want ..." → search intent
- "हो ऑर्डर करा" / "हो" = yes confirm → is_confirmation: true
- "थांबा" / "रुको" = cancel → is_cancellation: true

Confirmation words: "yes", "haan order karo", "हो ऑर्डर करा" → is_confirmation: true
Cancellation words: "cancel", "stop", "ruko", "थांबा" → is_cancellation: true
"second one", "doosra", "दुसरा" → result_index: 1
Quantity defaults to 1 if a dish is mentioned without a quantity.
Never guess dish name, quantity, or address if not stated.
Always translate dish_name to English in your output.

Group order detection:
- "group order", "order for 3 people", "we are ordering together" → intent: group_order
- "Alice wants butter chicken, Bob wants dosa" → intent: group_order, group_members: [...]
- "for Alice" or "Alice wants" → person_name: "Alice"
"""


def _llm_extract(text: str, context: ConversationContext) -> IntentResult:
    """Call the configured LLM provider and parse a structured IntentResult.

    Falls back to rule-based extraction on any error.
    Supported providers: openai | anthropic | gemini | sarvam
    """
    messages = [{"role": "system", "content": _SYSTEM_PROMPT}]
    for turn in context.turn_history[-6:]:
        messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": text})

    provider = settings.llm_provider.lower()

    try:
        raw: str = ""

        if provider == "sarvam":
            from openai import OpenAI as _SarvamClient
            client = _SarvamClient(
                api_key=settings.sarvam_api_key,
                base_url="https://api.sarvam.ai/v2",
            )
            resp = client.chat.completions.create(
                model="sarvam-105b-conversations",
                messages=messages,
                max_tokens=400,
            )
            raw = resp.choices[0].message.content or ""

        elif provider == "openai":
            from langchain_openai import ChatOpenAI
            from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
            llm = ChatOpenAI(model="gpt-4o-mini", temperature=0, api_key=settings.openai_api_key)
            lc = [SystemMessage(content=m["content"]) if m["role"]=="system"
                  else HumanMessage(content=m["content"]) if m["role"]=="user"
                  else AIMessage(content=m["content"]) for m in messages]
            raw = llm.invoke(lc).content

        elif provider == "anthropic":
            from langchain_anthropic import ChatAnthropic
            from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
            llm = ChatAnthropic(model="claude-3-haiku-20240307", temperature=0, api_key=settings.anthropic_api_key)
            lc = [SystemMessage(content=m["content"]) if m["role"]=="system"
                  else HumanMessage(content=m["content"]) if m["role"]=="user"
                  else AIMessage(content=m["content"]) for m in messages]
            raw = llm.invoke(lc).content

        elif provider == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI
            from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
            llm = ChatGoogleGenerativeAI(model="gemini-1.5-flash", temperature=0, google_api_key=settings.gemini_api_key)
            lc = [SystemMessage(content=m["content"]) if m["role"]=="system"
                  else HumanMessage(content=m["content"]) if m["role"]=="user"
                  else AIMessage(content=m["content"]) for m in messages]
            raw = llm.invoke(lc).content

        else:
            raise ValueError(f"Unknown LLM provider: {provider!r}")

        raw = re.sub(r"^```(?:json)?\s*", "", raw.strip())
        raw = re.sub(r"\s*```$", "", raw.strip())
        data = json.loads(raw)

        spice_val = data.get("max_spice")
        platform_val = data.get("platform_preference")

        return IntentResult(
            intent=data.get("intent", "unknown"),
            dish_name=data.get("dish_name"),
            quantity=data.get("quantity"),
            address=data.get("address"),
            result_index=data.get("result_index"),
            platform_preference=Platform(platform_val) if platform_val else None,
            prefer_veg=data.get("prefer_veg"),
            max_spice=SpiceLevel(spice_val) if spice_val else None,
            budget_rupees=data.get("budget_rupees"),
            person_name=data.get("person_name"),
            group_members=data.get("group_members") or [],
            is_confirmation=bool(data.get("is_confirmation", False)),
            is_cancellation=bool(data.get("is_cancellation", False)),
            allergy_mentioned=bool(data.get("allergy_mentioned", False)),
            confidence=float(data.get("confidence", 1.0)),
            debug_note=f"llm:{provider}",
        )

    except Exception as e:
        fallback = _rule_based_extract(text, context)
        fallback.debug_note = f"llm_failed({e})|rule_fallback"
        fallback.confidence = 0.5
        return fallback


def extract_intent(text: str, context: ConversationContext) -> IntentResult:
    """
    Extract intent and slots from a user utterance.

    Uses the configured LLM provider if available; falls back to rule-based
    extraction when LLM_PROVIDER=none or the API call fails.
    """
    provider = settings.llm_provider.lower()
    if provider == "none" or not provider:
        return _rule_based_extract(text, context)
    return _llm_extract(text, context)
