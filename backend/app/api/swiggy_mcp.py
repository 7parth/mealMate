"""FastAPI routes for optional Live Swiggy MCP (search & cart only).

Checkout remains simulated — `place_food_order` is never called.
"""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.mcp import swiggy_client
from app.mcp.swiggy_client import SwiggyAuthRequiredError, SwiggyToolError

router = APIRouter(prefix="/swiggy-mcp", tags=["swiggy-mcp"])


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


@router.get("/status")
def mcp_status() -> dict[str, bool]:
    return {"connected": swiggy_client.is_connected()}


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
    return {"connected": False}


@router.get("/addresses")
async def list_addresses(page: int = 1) -> dict[str, Any]:
    try:
        return await swiggy_client.get_addresses(page=page)
    except SwiggyAuthRequiredError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except SwiggyToolError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/search")
async def search_live_menu(body: SearchMenuRequest) -> dict[str, Any]:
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
