"""FastAPI routes for optional Live Swiggy MCP (search & cart only).

Checkout remains simulated — `place_food_order` is never called.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.mcp import swiggy_client
from app.mcp.address_flow import (
    McpAddressSessionState,
    handle_mcp_address_turn,
    init_mcp_addresses,
    is_change_address_request,
    match_mcp_address,
)
from app.mcp.swiggy_client import SwiggyAuthRequiredError, SwiggyToolError

router = APIRouter(prefix="/swiggy-mcp", tags=["swiggy-mcp"])
_mcp_address_sessions: dict[str, McpAddressSessionState] = {}
_REPLAY_FIXTURE_PATH = Path(__file__).resolve().parents[1] / "mcp" / "fixtures" / "demo_mcp_replay.json"


def _is_demo_replay() -> bool:
    return os.getenv("DEMO_MODE", "0") == "1"


def _load_replay_fixture() -> dict[str, Any]:
    return json.loads(_REPLAY_FIXTURE_PATH.read_text(encoding="utf-8"))


class SearchMenuRequest(BaseModel):
    query: str
    address_id: str
    restaurant_id: Optional[str] = None
    veg_only: Optional[bool] = None


class AddToCartRequest(BaseModel):
    restaurant_id: str
    restaurant_name: str
    address_id: str
    menu_item_id: str
    quantity: int = 1


class SelectAddressRequest(BaseModel):
    address_id: str
    session_id: str = "default"


class MatchAddressRequest(BaseModel):
    query: str
    session_id: str = "default"
    lang: str = "en-IN"
    last_query: Optional[str] = None
    previous_cart: Optional[dict[str, Any]] = None


@router.get("/status")
def mcp_status() -> dict[str, Any]:
    if _is_demo_replay():
        return {"connected": True, "replay": True}
    return {"connected": swiggy_client.is_connected(), "replay": False}


@router.get("/auth/start")
async def auth_start(
    redirect_uri: str = Query(
        default="http://localhost:3000/api/swiggy-mcp/auth/callback"
    ),
) -> dict[str, str]:
    try:
        authorize_url, state = await swiggy_client.build_authorize_url(redirect_uri)
        return {"authorize_url": authorize_url, "state": state}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to start Swiggy OAuth: {exc}") from exc


@router.get("/auth/callback", response_class=HTMLResponse)
async def auth_callback(code: str = Query(...), state: str = Query(...)) -> HTMLResponse:
    try:
        await swiggy_client.exchange_code(code=code, state=state)
    except SwiggyAuthRequiredError as exc:
        return HTMLResponse(
            f"""<!doctype html><html><body style="font-family:sans-serif;padding:2rem;">
            <h2>Swiggy MCP Sign-in Failed</h2>
            <p>{exc}</p>
            <button onclick="window.close()">Close</button>
            </body></html>""",
            status_code=400,
        )

    return HTMLResponse(
        """<!doctype html><html><body style="font-family:sans-serif;padding:2rem;background:#FAF5EF;color:#2C1E18;">
        <h2>Swiggy MCP Connected!</h2>
        <p>You can close this window and return to MealMate.</p>
        <script>
          if (window.opener) {
            window.opener.postMessage({ type: "swiggy-mcp-connected" }, "*");
          }
          setTimeout(() => window.close(), 800);
        </script>
        </body></html>"""
    )


@router.post("/auth/logout")
def auth_logout() -> dict[str, bool]:
    swiggy_client.disconnect()
    _mcp_address_sessions.clear()
    return {"connected": False}


@router.get("/addresses")
async def list_addresses(page: int = 1, session_id: str = "default") -> dict[str, Any]:
    if _is_demo_replay():
        fx = _load_replay_fixture()
        return {
            "addresses": fx["addresses"],
            "resolution": {"defaultAddressId": fx["addresses"][0]["id"]},
            "replay": True,
        }
    try:
        res = await swiggy_client.get_addresses(page=page)
        st = _mcp_address_sessions.setdefault(session_id, McpAddressSessionState())
        st.addresses = list(res.get("addresses") or [])
        default_id = (res.get("resolution") or {}).get("defaultAddressId")
        st.selected_address = next((a for a in st.addresses if a.get("id") == default_id), None)
        st.initialized = True
        return res
    except SwiggyAuthRequiredError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except SwiggyToolError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/addresses/select")
async def select_live_address(body: SelectAddressRequest) -> dict[str, Any]:
    try:
        res = await swiggy_client.select_address(address_id=body.address_id)
        st = _mcp_address_sessions.setdefault(body.session_id, McpAddressSessionState())
        if res.get("addresses"):
            st.addresses = list(res["addresses"])
        st.selected_address = next((a for a in st.addresses if a.get("id") == body.address_id), st.selected_address)
        st.address_confirmed = False
        st.pending_checkout_confirm = False
        st.checkout_read_back = False
        st.initialized = True
        return res
    except SwiggyAuthRequiredError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except SwiggyToolError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/addresses/match")
async def match_live_address(body: MatchAddressRequest) -> dict[str, Any]:
    try:
        st = _mcp_address_sessions.setdefault(body.session_id, McpAddressSessionState())
        if not st.initialized:
            await init_mcp_addresses(st)
        matched = match_mcp_address(body.query, st.addresses)
        is_change = is_change_address_request(body.query)
        if not matched and not is_change:
            return {"handled": False, "matched": None, "is_change_request": False}
        return await handle_mcp_address_turn(
            st,
            body.query,
            lang=body.lang,
            last_query=body.last_query,
            previous_cart=body.previous_cart,
        )
    except SwiggyAuthRequiredError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except SwiggyToolError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/search")
async def search_live_menu(body: SearchMenuRequest) -> dict[str, Any]:
    if _is_demo_replay():
        fx = _load_replay_fixture()
        q = (body.query or "").strip().lower()
        items = [
            it for it in fx["menu_items"]
            if not q or q in it["name"].lower() or q in it["restaurant_name"].lower()
        ]
        return {"items": items or fx["menu_items"], "replay": True}
    try:
        return await swiggy_client.search_menu(
            query=body.query,
            address_id=body.address_id,
            restaurant_id=body.restaurant_id,
            veg_only=body.veg_only,
        )
    except SwiggyAuthRequiredError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except SwiggyToolError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/cart/add")
async def add_live_cart_item(body: AddToCartRequest) -> dict[str, Any]:
    try:
        await swiggy_client.update_food_cart(
            restaurant_id=body.restaurant_id,
            restaurant_name=body.restaurant_name,
            address_id=body.address_id,
            cart_items=[{"menu_item_id": body.menu_item_id, "quantity": body.quantity}],
        )
        # Per Swiggy MCP docs: always follow update_food_cart with get_food_cart
        return await swiggy_client.get_food_cart(
            address_id=body.address_id,
            restaurant_name=body.restaurant_name,
        )
    except SwiggyAuthRequiredError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except SwiggyToolError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/cart")
async def get_live_cart(
    address_id: str = Query(...),
    restaurant_name: Optional[str] = Query(default=None),
) -> dict[str, Any]:
    try:
        return await swiggy_client.get_food_cart(
            address_id=address_id,
            restaurant_name=restaurant_name,
        )
    except SwiggyAuthRequiredError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except SwiggyToolError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/cart/flush")
async def flush_live_cart() -> dict[str, Any]:
    try:
        return await swiggy_client.call_food_tool("flush_food_cart", {})
    except SwiggyAuthRequiredError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except SwiggyToolError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/orders/recent")
async def get_recent_live_orders() -> dict[str, Any]:
    try:
        return await swiggy_client.call_food_tool("get_food_orders", {})
    except SwiggyAuthRequiredError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except SwiggyToolError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
