"""Tests for the Swiggy-style browseable menu catalog and direct storefront cart API."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.main import app


def test_menu_catalog_lists_simulated_swiggy_dishes_and_filters():
    client = TestClient(app)

    res = client.get("/api/menu")
    assert res.status_code == 200
    data = res.json()
    assert data["platform"] == "swiggy"
    assert data["simulated"] is True
    assert len(data["items"]) >= 10
    assert len(data["picked_for_you"]) >= 1
    assert len(data["cuisines"]) >= 2

    # Filter veg + under 200
    veg_res = client.get("/api/menu", params={"diet": "veg", "max_budget": 200})
    assert veg_res.status_code == 200
    veg_data = veg_res.json()
    assert len(veg_data["items"]) >= 1
    for item in veg_data["items"]:
        assert item["diet_type"] == "veg"
        assert item["grand_total"] <= 200


def test_menu_cart_actions_and_restaurant_conflict():
    client = TestClient(app)
    s_resp = client.post("/api/sessions", json={"language": "en-IN"})
    assert s_resp.status_code == 200
    sid = s_resp.json()["session_id"]

    catalog = client.get("/api/menu").json()["items"]
    first = catalog[0]
    other = next(it for it in catalog if it["restaurant"] != first["restaurant"])

    # Add first item
    add_res = client.post(
        "/api/menu/cart",
        json={"session_id": sid, "action": "add", "listing_id": first["listing_id"], "quantity": 1},
    )
    assert add_res.status_code == 200
    d1 = add_res.json()
    assert d1["conflict"] is None
    assert len(d1["cart"]) == 1
    assert d1["cart"][0]["quantity"] == 1
    assert d1["grand_total_rupees"] == first["grand_total"]

    # Increment quantity
    inc_res = client.post(
        "/api/menu/cart",
        json={"session_id": sid, "action": "inc", "listing_id": first["listing_id"]},
    )
    assert inc_res.status_code == 200
    assert inc_res.json()["cart"][0]["quantity"] == 2

    # Adding from different restaurant triggers replace_cart conflict
    conflict_res = client.post(
        "/api/menu/cart",
        json={"session_id": sid, "action": "add", "listing_id": other["listing_id"], "quantity": 1},
    )
    assert conflict_res.status_code == 200
    c_data = conflict_res.json()
    assert c_data["conflict"] is not None
    assert c_data["conflict"]["type"] == "replace_cart"
    assert c_data["cart"][0]["listing_id"] == first["listing_id"]

    # Confirm replace swaps cleanly
    rep_res = client.post(
        "/api/menu/cart",
        json={"session_id": sid, "action": "replace", "listing_id": other["listing_id"], "quantity": 1},
    )
    assert rep_res.status_code == 200
    r_data = rep_res.json()
    assert len(r_data["cart"]) == 1
    assert r_data["cart"][0]["listing_id"] == other["listing_id"]

    # Decrement from 1 removes item
    dec_res = client.post(
        "/api/menu/cart",
        json={"session_id": sid, "action": "dec", "listing_id": other["listing_id"]},
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["cart"] == []
