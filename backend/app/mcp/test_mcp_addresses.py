"""Tests for Swiggy MCP live-mode address caching, switching, safety, and demo isolation."""

from __future__ import annotations

from app.agent.graph import default_state, run_turn


def _run(coro):
    """Drive an immediate mocked coroutine without opening an event-loop socketpair."""
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value
from app.mcp import swiggy_client
from app.mcp.address_flow import (
    McpAddressSessionState,
    build_mcp_checkout_readback,
    confirm_mcp_checkout,
    format_mcp_cart_header,
    handle_mcp_address_turn,
    init_mcp_addresses,
)

SAMPLE_ADDRESSES = [
    {
        "id": "addr_home",
        "addressCategory": "Home",
        "addressLine": "Koregaon Park Lane 7, Pune 411001",
    },
    {
        "id": "addr_office",
        "addressCategory": "Office",
        "addressLine": "Magarpatta Cybercity Tower 4, Pune 411028",
    },
]


def test_account_with_selected_address_shows_in_cart_and_confirms_once(monkeypatch):
    async def fake_get_addresses(page: int = 1, selected_address_id=None):
        return {
            "addresses": SAMPLE_ADDRESSES,
            "resolution": {"defaultAddressId": "addr_home"},
        }

    monkeypatch.setattr(swiggy_client, "get_addresses", fake_get_addresses)

    st = McpAddressSessionState()
    _run(init_mcp_addresses(st))

    assert st.selected_address is not None
    assert st.selected_address["id"] == "addr_home"
    header = format_mcp_cart_header(st.selected_address)
    assert header is not None
    assert header.startswith("Delivering to: Home, Koregaon Park")

    cart = {
        "restaurant": {"id": "r1", "name": "Biryani Blues"},
        "items": [{"menu_item_id": "m1", "name": "Veg Biryani", "quantity": 1, "final_price": 220}],
        "pricing": {"to_pay": 250},
    }

    # First read-back asks to confirm address once + clarifies checkout is simulated
    rb1 = build_mcp_checkout_readback(st, cart)
    assert "Simulated demo checkout (no real order or payment takes place)." in rb1
    assert "Deliver to Home (Koregaon Park" in rb1
    assert "Say yes, or say change address." in rb1
    assert "Biryani Blues" in rb1
    assert "₹250" in rb1

    # Clear yes confirms address & checkout
    assert confirm_mcp_checkout(st, "yes") is True
    assert st.address_confirmed is True

    # Subsequent read-back in the same session does not ask to confirm address again
    rb2 = build_mcp_checkout_readback(st, cart)
    assert "Say yes, or say change address." not in rb2
    assert "Say yes to confirm." in rb2


def test_account_without_selected_address_exposes_account_chips(monkeypatch):
    async def fake_get_addresses(page: int = 1, selected_address_id=None):
        return {
            "addresses": SAMPLE_ADDRESSES,
            "resolution": {"defaultAddressId": None},
        }

    monkeypatch.setattr(swiggy_client, "get_addresses", fake_get_addresses)

    st = McpAddressSessionState()
    _run(init_mcp_addresses(st))
    assert st.selected_address is None
    assert len(st.addresses) == 2

    res = _run(handle_mcp_address_turn(st, "change address", lang="en-IN"))
    assert res["show_account_chips"] is True
    assert len(res["addresses"]) == 2
    assert "Home" in res["response_text"] and "Office" in res["response_text"]


def test_office_switches_to_account_office_and_rechecks_cart(monkeypatch):
    selected_calls: list[str] = []

    async def fake_get_addresses(page: int = 1, selected_address_id=None):
        if selected_address_id:
            selected_calls.append(selected_address_id)
        return {
            "addresses": SAMPLE_ADDRESSES,
            "resolution": {"defaultAddressId": selected_address_id or "addr_home"},
        }

    async def fake_search_menu(query: str, address_id: str, restaurant_id=None, veg_only=None):
        return {"items": [{"name": "Veg Biryani", "price": 240}]}

    async def fake_get_food_cart(address_id: str, restaurant_name=None):
        return {
            "data": {
                "restaurant": {"id": "r1", "name": "Biryani Blues"},
                "items": [{"menu_item_id": "m1", "name": "Veg Biryani", "quantity": 1, "final_price": 240}],
                "pricing": {"to_pay": 280},
            }
        }

    monkeypatch.setattr(swiggy_client, "get_addresses", fake_get_addresses)
    monkeypatch.setattr(swiggy_client, "search_menu", fake_search_menu)
    monkeypatch.setattr(swiggy_client, "get_food_cart", fake_get_food_cart)

    st = McpAddressSessionState()
    _run(init_mcp_addresses(st))
    prev_cart = {
        "restaurant": {"id": "r1", "name": "Biryani Blues"},
        "items": [{"menu_item_id": "m1", "name": "Veg Biryani", "quantity": 1, "final_price": 220}],
        "pricing": {"to_pay": 250},
    }

    res = _run(
        handle_mcp_address_turn(
            st,
            "office",
            lang="en-IN",
            last_query="veg biryani",
            previous_cart=prev_cart,
        )
    )
    assert selected_calls == ["addr_office"]
    assert st.selected_address is not None
    assert st.selected_address["id"] == "addr_office"
    assert "Office" in res["response_text"]
    assert "₹250 to ₹280" in res["response_text"]


def test_free_text_address_is_rejected_in_live_mcp_mode(monkeypatch):
    async def fake_get_addresses(page: int = 1, selected_address_id=None):
        return {
            "addresses": SAMPLE_ADDRESSES,
            "resolution": {"defaultAddressId": "addr_home"},
        }

    monkeypatch.setattr(swiggy_client, "get_addresses", fake_get_addresses)

    st = McpAddressSessionState()
    _run(init_mcp_addresses(st))

    res = _run(handle_mcp_address_turn(st, "42 MG Road near metro station", lang="en-IN"))
    assert res["handled"] is True
    assert st.selected_address["id"] == "addr_home"
    assert res["show_account_chips"] is True
    assert "Free-text addresses are not accepted" in res["response_text"]


def test_demo_mode_keeps_local_hostel_home_office_flow():
    from app.agent.semantic_router import SemanticRouter
    from app.agent.test_nlu_accuracy import _InMemoryVectorStore, _StubEmbedder

    store = _InMemoryVectorStore(
        fixed_neighbors=[{"intent": "confirm_order", "language": "en", "text": "confirm order", "similarity": 0.95}] * 5
    )
    router = SemanticRouter(store=store, embedder=_StubEmbedder())
    state = default_state(language="en-IN")
    state["cart"] = [
        {
            "listing_id": 10,
            "platform": "swiggy",
            "dish_name": "Veg Biryani",
            "restaurant_name": "Test Kitchen",
            "quantity": 1,
            "grand_total_paise": 15000,
        }
    ]
    s1 = run_turn(state, "confirm order", db=None, router=router)  # type: ignore[arg-type]
    assert "Deliver to Hostel?" in s1["response_text"]
    assert "(Hostel, Home, Office)" in s1["response_text"]
