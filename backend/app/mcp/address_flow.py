"""Swiggy MCP live-mode address caching, matching, switching, and checkout safety."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional

from rapidfuzz import fuzz

from app.agent.llm import _phonetic_normalize
from app.mcp import swiggy_client

_CHANGE_ADDRESS_PATTERNS = [
    r"\bchange\s+(?:my\s+|the\s+)?address\b",
    r"\bswitch\s+(?:my\s+|the\s+)?address\b",
    r"\b(?:other|another|different)\s+address\b",
    r"\bdusra\s+pata\b",
    r"\bpata\s+badl(?:o|na|a)\b",
    r"दुसरा\s+पत्ता",
    r"पत्ता\s+बदला",
    r"दूसरा\s+पता",
    r"पता\s+बदल",
]

# Cross-lingual aliases for common Swiggy address categories/tags
_CATEGORY_ALIASES: dict[str, set[str]] = {
    "home": {"home", "ghar", "house", "घर", "घरी", "hom"},
    "office": {"office", "work", "ofis", "ofice", "ऑफिस", "कार्यालय", "कामाचे", "काम", "दफ्तर"},
    "hostel": {"hostel", "hostle", "hostile", "dorm", "pg", "हॉस्टल", "हॉस्टेल"},
    "other": {"other", "friends", "friend", "इतर", "अन्य"},
}

_YES_WORDS = {"yes", "yeah", "yep", "ok", "okay", "confirm", "haan", "ha", "ho", "hoy", "हाँ", "हा", "हो", "होय", "जी", "ठीक"}


def _is_clear_yes(text: str) -> bool:
    t = text.strip().lower()
    if any(w in t.split() for w in _YES_WORDS):
        return True
    return any(w in text for w in ("हाँ", "होय", "हो,", "जी हाँ", "कन्फर्म"))


def is_change_address_request(text: str) -> bool:
    t = text.strip().lower()
    return any(re.search(p, t, re.IGNORECASE) for p in _CHANGE_ADDRESS_PATTERNS)


def _address_label(addr: dict[str, Any]) -> str:
    return (
        (addr.get("addressCategory") or "").strip()
        or (addr.get("addressTag") or "").strip()
        or (addr.get("label") or "").strip()
        or "Saved"
    )


def format_mcp_address_short(addr: dict[str, Any]) -> str:
    label = _address_label(addr)
    line = (addr.get("addressLine") or "").strip()
    short_line = line[:42].rstrip(" ,") + ("..." if len(line) > 42 else "")
    return f"{label}, {short_line}" if short_line else label


def format_mcp_cart_header(addr: Optional[dict[str, Any]]) -> Optional[str]:
    if not addr:
        return None
    return f"Delivering to: {format_mcp_address_short(addr)}"


def match_mcp_address(
    query: str,
    addresses: list[dict[str, Any]],
) -> Optional[dict[str, Any]]:
    """Match a user utterance against the account's saved Swiggy MCP addresses.

    Matches by label/category/tag, cross-lingual alias, phonetic normalization,
    and fuzzy similarity. Never accepts arbitrary free text as an address.
    """
    if not query or not addresses:
        return None
    q_clean = re.sub(r"^(?:deliver\s+to|send\s+to|address\s+is)\s+", "", query.strip(), flags=re.IGNORECASE).strip()
    q_lower = q_clean.lower()
    q_phon = _phonetic_normalize(q_clean)

    # Reject multi-word free-text street addresses that don't name any saved label
    q_tokens = [tok for tok in re.split(r"[\s,.:;!?]+", q_lower) if tok]

    # 1. Exact category/tag/alias match
    for addr in addresses:
        label = _address_label(addr)
        label_lower = label.lower()
        tag_lower = (addr.get("addressTag") or "").strip().lower()

        if q_lower == label_lower or (tag_lower and q_lower == tag_lower):
            return addr

        # Check canonical alias group for this address's label/tag
        for canon, aliases in _CATEGORY_ALIASES.items():
            if label_lower == canon or tag_lower == canon or label_lower in aliases:
                if q_lower in aliases or any(tok in aliases for tok in q_tokens) or any(a in q_clean for a in aliases if re.search(r"[\u0900-\u097F]", a)):
                    return addr

    # 2. Phonetic & fuzzy match against saved labels/tags only (short utterances <= 3 words)
    if len(q_tokens) <= 3:
        best_addr: Optional[dict[str, Any]] = None
        best_score = 0.0
        for addr in addresses:
            candidates = [
                _address_label(addr).lower(),
                (addr.get("addressTag") or "").strip().lower(),
            ]
            for cand in [c for c in candidates if c]:
                c_phon = _phonetic_normalize(cand)
                score = max(
                    fuzz.token_sort_ratio(q_lower, cand),
                    fuzz.token_sort_ratio(q_phon, c_phon) if q_phon and c_phon else 0.0,
                )
                if score >= 78 and score > best_score:
                    best_score = score
                    best_addr = addr
        if best_addr is not None:
            return best_addr

    return None


@dataclass
class McpAddressSessionState:
    addresses: list[dict[str, Any]] = field(default_factory=list)
    selected_address: Optional[dict[str, Any]] = None
    address_confirmed: bool = False
    pending_checkout_confirm: bool = False
    checkout_read_back: bool = False
    initialized: bool = False


async def init_mcp_addresses(session_state: McpAddressSessionState) -> McpAddressSessionState:
    """Fetch saved addresses and currently selected default from Swiggy MCP once per session."""
    if session_state.initialized and session_state.addresses:
        return session_state

    res = await swiggy_client.get_addresses(page=1)
    addresses = list(res.get("addresses") or [])
    default_id = (res.get("resolution") or {}).get("defaultAddressId")
    selected = next((a for a in addresses if a.get("id") == default_id), None)

    session_state.addresses = addresses
    session_state.selected_address = selected
    session_state.initialized = True
    return session_state


async def handle_mcp_address_turn(
    session_state: McpAddressSessionState,
    user_text: str,
    lang: str = "en-IN",
    last_query: Optional[str] = None,
    previous_cart: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Handle address selection/change in Live Swiggy MCP mode.

    Returns a dict with:
      - handled: bool
      - response_text: str
      - show_account_chips: bool
      - addresses: list[dict]
      - selected_address: Optional[dict]
      - updated_search: Optional[dict]
      - updated_cart: Optional[dict]
    """
    if not session_state.initialized:
        await init_mcp_addresses(session_state)

    if not session_state.addresses:
        msg = {
            "hi-IN": "आपके Swiggy अकाउंट में कोई सेव्ड पता नहीं मिला। कृपया Swiggy ऐप में एक पता जोड़ें।",
            "mr-IN": "तुमच्या Swiggy अकाउंटमध्ये कोणताही सेव्ह केलेला पत्ता सापडला नाही. कृपया Swiggy अॅपमध्ये पत्ता जोडा.",
            "en-IN": "No saved addresses found in your Swiggy account. Please add one in the Swiggy app.",
        }.get(lang, "No saved addresses found in your Swiggy account. Please add one in the Swiggy app.")
        return {
            "handled": True,
            "response_text": msg,
            "show_account_chips": False,
            "addresses": [],
            "selected_address": None,
            "updated_search": None,
            "updated_cart": None,
        }

    matched = match_mcp_address(user_text, session_state.addresses)
    if is_change_address_request(user_text) and matched is None:
        chips_text = ", ".join(format_mcp_address_short(a) for a in session_state.addresses[:5])
        msg = {
            "hi-IN": f"अपना Swiggy डिलीवरी पता चुनें: {chips_text}",
            "mr-IN": f"तुमचा Swiggy डिलिव्हरी पत्ता निवडा: {chips_text}",
            "en-IN": f"Choose one of your Swiggy addresses: {chips_text}",
        }.get(lang, f"Choose one of your Swiggy addresses: {chips_text}")
        return {
            "handled": True,
            "response_text": msg,
            "show_account_chips": True,
            "addresses": session_state.addresses,
            "selected_address": session_state.selected_address,
            "updated_search": None,
            "updated_cart": None,
        }

    if matched is not None:
        await swiggy_client.select_address(matched["id"])
        session_state.selected_address = matched
        session_state.address_confirmed = False
        session_state.pending_checkout_confirm = False
        session_state.checkout_read_back = False

        updated_search = None
        updated_cart = None
        change_notes: list[str] = []

        if last_query:
            updated_search = await swiggy_client.search_menu(
                query=last_query,
                address_id=matched["id"],
            )
            if not (updated_search.get("items") or []):
                change_notes.append("No matching items available at this address.")

        if previous_cart and (previous_cart.get("items") or []):
            rest_name = (previous_cart.get("restaurant") or {}).get("name")
            updated_cart = await swiggy_client.get_food_cart(
                address_id=matched["id"],
                restaurant_name=rest_name,
            )
            old_total = (previous_cart.get("pricing") or {}).get("to_pay")
            new_data = updated_cart.get("data") if isinstance(updated_cart, dict) and "data" in updated_cart else updated_cart
            new_total = ((new_data or {}).get("pricing") or {}).get("to_pay") if isinstance(new_data, dict) else None
            new_items = (new_data or {}).get("items") if isinstance(new_data, dict) else None
            if new_items is not None and len(new_items) == 0:
                change_notes.append("Previous cart items are unavailable at the new address.")
            elif old_total is not None and new_total is not None and new_total != old_total:
                change_notes.append(f"Cart total updated from ₹{old_total} to ₹{new_total}.")

        short = format_mcp_address_short(matched)
        base_msg = {
            "hi-IN": f"डिलीवरी पता {short} पर सेट किया गया।",
            "mr-IN": f"डिलिव्हरी पत्ता {short} वर सेट केला आहे.",
            "en-IN": f"Delivery address switched to {short}.",
        }.get(lang, f"Delivery address switched to {short}.")
        if change_notes:
            base_msg = f"{base_msg} {' '.join(change_notes)}"

        return {
            "handled": True,
            "response_text": base_msg,
            "show_account_chips": False,
            "addresses": session_state.addresses,
            "selected_address": matched,
            "updated_search": updated_search,
            "updated_cart": updated_cart,
        }

    # Free-text address rejection when no account address matched
    chips_text = ", ".join(_address_label(a) for a in session_state.addresses[:5])
    msg = {
        "hi-IN": f"लाइव Swiggy मोड में केवल आपके अकाउंट के पते ({chips_text}) चुने जा सकते हैं।",
        "mr-IN": f"लाइव्ह Swiggy मोडमध्ये फक्त तुमच्या अकाउंटमधील पत्ते ({chips_text}) निवडता येतात.",
        "en-IN": f"In Live Swiggy mode, please choose one of your saved account addresses ({chips_text}). Free-text addresses are not accepted.",
    }.get(
        lang,
        f"In Live Swiggy mode, please choose one of your saved account addresses ({chips_text}). Free-text addresses are not accepted.",
    )
    return {
        "handled": True,
        "response_text": msg,
        "show_account_chips": True,
        "addresses": session_state.addresses,
        "selected_address": session_state.selected_address,
        "updated_search": None,
        "updated_cart": None,
    }


def build_mcp_checkout_readback(
    session_state: McpAddressSessionState,
    cart: dict[str, Any],
    lang: str = "en-IN",
) -> str:
    """Build explicit live-mode read-back with restaurant, items, address (asked once), total, and LIVE warning."""
    rest_name = (cart.get("restaurant") or {}).get("name") or "Swiggy Restaurant"
    items = cart.get("items") or []
    items_summary = ", ".join(f"{it.get('quantity', 1)}x {it.get('name', 'Item')}" for it in items)
    total = (cart.get("pricing") or {}).get("to_pay")
    total_str = f"₹{total}" if total is not None else "₹?"

    addr = session_state.selected_address
    addr_label = _address_label(addr) if addr else "Saved address"
    addr_line = ((addr or {}).get("addressLine") or "").strip()
    short_line = addr_line[:36].rstrip(" ,")
    addr_display = f"{addr_label} ({short_line})" if short_line else addr_label

    session_state.checkout_read_back = True
    session_state.pending_checkout_confirm = True

    live_notice = "Simulated demo checkout (no real order or payment takes place)."
    if not session_state.address_confirmed and addr is not None:
        return (
            f"{live_notice} Order from {rest_name}: {items_summary}. "
            f"Final amount: {total_str}. "
            f"Deliver to {addr_display}? Say yes, or say change address."
        )
    return (
        f"{live_notice} Order from {rest_name}: {items_summary} to {addr_display}. "
        f"Final amount: {total_str}. Say yes to confirm."
    )


def confirm_mcp_checkout(
    session_state: McpAddressSessionState,
    user_text: str,
) -> bool:
    """Only confirm live checkout after explicit read-back and a clear yes."""
    if not (session_state.pending_checkout_confirm and session_state.checkout_read_back):
        return False
    if not _is_clear_yes(user_text):
        return False
    session_state.address_confirmed = True
    session_state.pending_checkout_confirm = False
    return True
