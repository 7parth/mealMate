"""Swiggy MCP client: OAuth 2.1 (PKCE + DCR) and Streamable HTTP Food tools.

IMPORTANT: MealMate uses Swiggy MCP ONLY for live address lookup, restaurant/menu
search, and cart preview/pricing (`get_addresses`, `search_restaurants`,
`search_menu`, `update_food_cart`, `get_food_cart`).
`place_food_order` and `confirm_order` are intentionally NOT exposed or called —
checkout always remains simulated.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlencode

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

SWIGGY_AUTH_BASE = "https://mcp.swiggy.com"
SWIGGY_FOOD_MCP_URL = "https://mcp.swiggy.com/food"
OAUTH_SCOPE = "mcp:tools mcp:resources"


class SwiggyAuthRequiredError(RuntimeError):
    """Raised when no valid Swiggy OAuth token is present or refresh fails."""


class SwiggyToolError(RuntimeError):
    """Raised when a Swiggy MCP tool call returns an error."""


@dataclass
class _PendingAuth:
    code_verifier: str
    redirect_uri: str
    client_id: str
    created_at: float


@dataclass
class _TokenBundle:
    access_token: str
    refresh_token: Optional[str]
    expires_at: float


# In-memory state + encrypted local cache (never persisted in plaintext)
_registered_clients: dict[str, str] = {}   # redirect_uri -> client_id
_pending_states: dict[str, _PendingAuth] = {}  # state -> _PendingAuth
_token_store: dict[str, _TokenBundle] = {}     # key ("default") -> _TokenBundle
_TOKEN_CACHE_PATH = Path(__file__).resolve().parents[3] / "data" / ".swiggy_token.enc"


def _token_cipher_key() -> bytes:
    secret = (
        os.getenv("SWIGGY_TOKEN_SECRET")
        or os.getenv("AUTH_SECRET")
        or os.getenv("DATABASE_URL")
        or "mealmate-local-swiggy-mcp-key"
    )
    return hashlib.sha256(secret.encode("utf-8")).digest()


def _xor_keystream(data: bytes, key: bytes, nonce: bytes) -> bytes:
    out = bytearray(len(data))
    counter = 0
    offset = 0
    while offset < len(data):
        block = hashlib.sha256(key + nonce + counter.to_bytes(4, "big")).digest()
        take = min(len(block), len(data) - offset)
        for i in range(take):
            out[offset + i] = data[offset + i] ^ block[i]
        offset += take
        counter += 1
    return bytes(out)


def _save_token_cache() -> None:
    try:
        payload = json.dumps(
            {
                k: {
                    "access_token": v.access_token,
                    "refresh_token": v.refresh_token,
                    "expires_at": v.expires_at,
                }
                for k, v in _token_store.items()
            }
        ).encode("utf-8")
        key = _token_cipher_key()
        nonce = os.urandom(16)
        ciphertext = _xor_keystream(payload, key, nonce)
        mac = hmac.new(key, nonce + ciphertext, hashlib.sha256).digest()
        _TOKEN_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        _TOKEN_CACHE_PATH.write_text(
            base64.urlsafe_b64encode(nonce + mac + ciphertext).decode("ascii"),
            encoding="utf-8",
        )
    except Exception:
        pass


def _load_token_cache() -> None:
    if not _TOKEN_CACHE_PATH.exists():
        return
    try:
        raw = base64.urlsafe_b64decode(_TOKEN_CACHE_PATH.read_text(encoding="utf-8").strip())
        if len(raw) < 48:
            return
        nonce, mac, ciphertext = raw[:16], raw[16:48], raw[48:]
        key = _token_cipher_key()
        expected_mac = hmac.new(key, nonce + ciphertext, hashlib.sha256).digest()
        if not hmac.compare_digest(mac, expected_mac):
            return
        plaintext = _xor_keystream(ciphertext, key, nonce)
        parsed = json.loads(plaintext.decode("utf-8"))
        for k, v in parsed.items():
            if isinstance(v, dict) and v.get("access_token"):
                _token_store[k] = _TokenBundle(
                    access_token=str(v["access_token"]),
                    refresh_token=v.get("refresh_token"),
                    expires_at=float(v.get("expires_at", 0.0)),
                )
    except Exception:
        pass


_load_token_cache()


def _pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


async def _ensure_client_id(redirect_uri: str) -> str:
    """Register a dynamic OAuth client (RFC 7591) for the given redirect_uri."""
    if redirect_uri in _registered_clients:
        return _registered_clients[redirect_uri]

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            f"{SWIGGY_AUTH_BASE}/auth/register",
            json={
                "client_name": "MealMate AI (Local)",
                "redirect_uris": [redirect_uri],
                "grant_types": ["authorization_code", "refresh_token"],
                "response_types": ["code"],
                "token_endpoint_auth_method": "none",
            },
        )
        resp.raise_for_status()
        data = resp.json()
        client_id = data["client_id"]
        _registered_clients[redirect_uri] = client_id
        return client_id


async def build_authorize_url(redirect_uri: str) -> tuple[str, str]:
    """Create PKCE challenge, register DCR client, and return (auth_url, state)."""
    client_id = await _ensure_client_id(redirect_uri)
    verifier, challenge = _pkce_pair()
    state = secrets.token_urlsafe(24)

    _pending_states[state] = _PendingAuth(
        code_verifier=verifier,
        redirect_uri=redirect_uri,
        client_id=client_id,
        created_at=time.time(),
    )

    params = urlencode(
        {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "state": state,
            "scope": OAUTH_SCOPE,
        }
    )
    return f"{SWIGGY_AUTH_BASE}/auth/authorize?{params}", state


async def exchange_code(code: str, state: str, key: str = "default") -> dict[str, Any]:
    """Exchange authorization code + PKCE verifier for access/refresh tokens."""
    pending = _pending_states.pop(state, None)
    if not pending:
        raise SwiggyAuthRequiredError("Invalid or expired OAuth state.")

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            f"{SWIGGY_AUTH_BASE}/auth/token",
            json={
                "grant_type": "authorization_code",
                "code": code,
                "code_verifier": pending.code_verifier,
                "redirect_uri": pending.redirect_uri,
                "client_id": pending.client_id,
            },
        )
        if not resp.is_success:
            raise SwiggyAuthRequiredError(f"Token exchange failed ({resp.status_code}): {resp.text}")
        data = resp.json()

    expires_in = int(data.get("expires_in", 432000))
    _token_store[key] = _TokenBundle(
        access_token=data["access_token"],
        refresh_token=data.get("refresh_token"),
        expires_at=time.time() + expires_in,
    )
    _save_token_cache()
    return {"connected": True, "expires_in": expires_in}


async def _refresh_token(bundle: _TokenBundle, key: str = "default") -> _TokenBundle:
    if not bundle.refresh_token:
        _token_store.pop(key, None)
        raise SwiggyAuthRequiredError("No refresh token available. Please reconnect Swiggy.")

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            f"{SWIGGY_AUTH_BASE}/auth/token",
            json={
                "grant_type": "refresh_token",
                "refresh_token": bundle.refresh_token,
            },
        )
        if not resp.is_success:
            _token_store.pop(key, None)
            raise SwiggyAuthRequiredError("Swiggy session expired. Please reconnect.")
        data = resp.json()

    expires_in = int(data.get("expires_in", 2592000))
    updated = _TokenBundle(
        access_token=data["access_token"],
        refresh_token=data.get("refresh_token") or bundle.refresh_token,
        expires_at=time.time() + expires_in,
    )
    _token_store[key] = updated
    _save_token_cache()
    return updated


async def get_valid_access_token(key: str = "default") -> str:
    bundle = _token_store.get(key)
    if not bundle:
        raise SwiggyAuthRequiredError("Not connected to Swiggy MCP. Please sign in first.")
    # Proactively refresh when <= 60s remain
    if bundle.expires_at - time.time() <= 60:
        bundle = await _refresh_token(bundle, key=key)
    return bundle.access_token


def is_connected(key: str = "default") -> bool:
    if key not in _token_store:
        _load_token_cache()
    bundle = _token_store.get(key)
    return bool(bundle and bundle.access_token)


def disconnect(key: str = "default") -> None:
    _token_store.pop(key, None)
    if not _token_store:
        try:
            _TOKEN_CACHE_PATH.unlink(missing_ok=True)
        except Exception:
            pass
    else:
        _save_token_cache()


# ── Tool result parsing (from Swiggy Builders Club read-tool-results.md) ──────

def _failed(payload: Any) -> bool:
    return isinstance(payload, dict) and payload.get("success") is False and payload.get("error") is not None


def read_tool_data(result: Any) -> Any:
    """Extract machine-readable payload from an MCP CallToolResult."""
    structured = getattr(result, "structured_content", None) or getattr(
        result, "structuredContent", None
    )
    content = getattr(result, "content", None) or []
    text = next((getattr(b, "text", None) for b in content if getattr(b, "type", None) == "text"), None)

    envelope = None
    if text:
        try:
            envelope = json.loads(text)
        except json.JSONDecodeError:
            pass

    is_err = bool(getattr(result, "is_error", False) or getattr(result, "isError", False))
    if is_err or _failed(structured) or _failed(envelope):
        error = (structured or {}).get("error") or (envelope or {}).get("error")
        message = error.get("message") if isinstance(error, dict) else error
        raise SwiggyToolError(message or text or "Swiggy MCP tool call failed")

    if structured:
        return structured

    if isinstance(envelope, dict):
        siblings = {k: v for k, v in envelope.items() if k not in ("success", "message", "data")}
        if "data" not in envelope:
            return siblings
        data = envelope["data"]
        return {**siblings, **data} if isinstance(data, dict) else data

    raise SwiggyToolError("Swiggy MCP tool result had no machine-readable payload")


# ── Core Streamable HTTP caller ───────────────────────────────────────────────

ALLOWED_FOOD_TOOLS = {
    "get_addresses",
    "search_restaurants",
    "get_restaurant_menu",
    "search_menu",
    "update_food_cart",
    "get_food_cart",
    "flush_food_cart",
    "get_food_orders",
}


async def call_food_tool(
    tool_name: str,
    arguments: dict[str, Any],
    key: str = "default",
) -> Any:
    """Call a whitelisted Swiggy Food MCP tool with automatic 401 token refresh."""
    if tool_name not in ALLOWED_FOOD_TOOLS:
        raise ValueError(f"Tool '{tool_name}' is not allowed in search/cart-only mode.")

    async def _invoke(token: str) -> Any:
        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(headers=headers, timeout=30.0) as http_client:
            async with streamable_http_client(SWIGGY_FOOD_MCP_URL, http_client=http_client) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool(tool_name, arguments=arguments)
                    return read_tool_data(result)

    token = await get_valid_access_token(key=key)
    try:
        return await _invoke(token)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 401:
            bundle = _token_store.get(key)
            if bundle:
                refreshed = await _refresh_token(bundle, key=key)
                return await _invoke(refreshed.access_token)
            raise SwiggyAuthRequiredError("Swiggy session unauthorized. Please reconnect.") from exc
        raise


# ── Typed helpers for search & cart-only flow ─────────────────────────────────

async def get_addresses(page: int = 1, selected_address_id: Optional[str] = None) -> dict[str, Any]:
    args: dict[str, Any] = {"page": page}
    if selected_address_id:
        args["selectedAddressId"] = selected_address_id
    return await call_food_tool("get_addresses", args)


async def select_address(address_id: str, page: int = 1) -> dict[str, Any]:
    """Select an account address on Swiggy MCP via get_addresses(selectedAddressId=...)."""
    return await get_addresses(page=page, selected_address_id=address_id)


async def search_restaurants(query: str, address_id: str, offset: int = 0) -> dict[str, Any]:
    return await call_food_tool(
        "search_restaurants",
        {"query": query, "addressId": address_id, "offset": offset},
    )


async def search_menu(
    query: str,
    address_id: str,
    restaurant_id: Optional[str] = None,
    veg_only: Optional[bool] = None,
) -> dict[str, Any]:
    args: dict[str, Any] = {"query": query, "addressId": address_id}
    if restaurant_id:
        args["restaurantIdOfAddedItem"] = restaurant_id
    if veg_only is True:
        args["vegFilter"] = 1
    return await call_food_tool("search_menu", args)


async def update_food_cart(
    restaurant_id: str,
    restaurant_name: str,
    address_id: str,
    cart_items: list[dict[str, Any]],
) -> dict[str, Any]:
    return await call_food_tool(
        "update_food_cart",
        {
            "restaurantId": restaurant_id,
            "restaurantName": restaurant_name,
            "addressId": address_id,
            "cartItems": cart_items,
        },
    )


async def get_food_cart(address_id: str, restaurant_name: Optional[str] = None) -> dict[str, Any]:
    args: dict[str, Any] = {"addressId": address_id}
    if restaurant_name:
        args["restaurantName"] = restaurant_name
    return await call_food_tool("get_food_cart", args)
