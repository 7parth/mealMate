"""Evaluation benchmark & integration tests for the 3-stage hybrid dish recommender."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.agent.graph import default_state, run_turn
from app.db.models import Base, Dish, Platform, PlatformListing, Restaurant
from app.db.session import SessionLocal
from app.main import app
from app.pricing.recommender import RecommendationContext, recommend_dishes
from app.seed.seed import RESTAURANTS, gst, paise


@pytest.fixture(scope="module")
def memory_db():
    """Fast in-memory SQLite catalog seeded with the exact simulated Swiggy dishes."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        for r_data in RESTAURANTS:
            rest = Restaurant(
                name=r_data["name"],
                cuisine=r_data["cuisine"],
                rating_tenths=r_data["rating_tenths"],
                locality=r_data["locality"],
            )
            db.add(rest)
            db.flush()
            for d_data in r_data["dishes"]:
                dish = Dish(
                    restaurant_id=rest.id,
                    name=d_data["name"],
                    description=d_data["description"],
                    diet_type=d_data["diet_type"],
                    spice_level=d_data["spice_level"],
                    base_price_paise=paise(d_data["base_price"]),
                )
                db.add(dish)
                db.flush()
                sw = d_data["listings"].get("swiggy")
                if sw:
                    item_p = paise(sw["price"])
                    db.add(
                        PlatformListing(
                            dish_id=dish.id,
                            platform=Platform.swiggy,
                            item_price_paise=item_p,
                            delivery_fee_paise=paise(sw["delivery"]),
                            platform_fee_paise=paise(sw["platform"]),
                            packaging_fee_paise=paise(sw["packaging"]),
                            tax_paise=gst(item_p),
                            coupon_discount_paise=paise(sw["coupon"]),
                            delivery_time_minutes=sw["time"],
                        )
                    )
        db.commit()
        yield db
    finally:
        db.close()


def test_symbolic_constraint_gate_zero_violations(memory_db):
    res = recommend_dishes(
        memory_db,
        RecommendationContext(
            veg_only=True,
            jain=True,
            no_onion_garlic=True,
            max_spice="mild",
            max_budget_rupees=150.0,
            limit=8,
            use_embeddings=False,
        ),
        history_override=[],
        bandit_override={},
    )
    assert len(res["items"]) >= 1
    for item in res["items"]:
        assert item["diet_type"] == "veg"
        assert item["jain_safe"] is True
        assert item["no_onion_garlic_safe"] is True
        assert item["grand_total"] <= 150.0
        assert item["spice_level"] == "mild"


def test_ist_meal_slot_adaptation(memory_db):
    breakfast = recommend_dishes(
        memory_db,
        RecommendationContext(meal_slot="breakfast", limit=4, use_embeddings=False),
        history_override=[],
        bandit_override={},
    )
    dinner = recommend_dishes(
        memory_db,
        RecommendationContext(meal_slot="dinner", limit=4, use_embeddings=False),
        history_override=[],
        bandit_override={},
    )
    bf_names = {it["dish"] for it in breakfast["items"]}
    dn_names = {it["dish"] for it in dinner["items"]}
    assert any("breakfast" in it["meal_slots"] for it in breakfast["items"])
    assert bf_names != dn_names


def test_food_net_cart_pairing_boost(memory_db):
    res = recommend_dishes(
        memory_db,
        RecommendationContext(
            cart_dish_names=["Chicken Biryani"],
            meal_slot="dinner",
            limit=4,
            use_embeddings=False,
        ),
        history_override=[],
        bandit_override={},
    )
    all_paired = res["paired_addons"] + res["items"]
    assert any(
        it["dish"] == "Raita" and "Pairs with Chicken Biryani" in it["reason"]
        for it in all_paired
    )


def test_two_tower_semantic_taste_generalization(memory_db):
    dum = (
        memory_db.query(PlatformListing)
        .join(Dish, PlatformListing.dish_id == Dish.id)
        .filter(Dish.name == "Hyderabadi Dum Biryani")
        .first()
    )
    assert dum is not None
    history = [
        {
            "event_type": "order_confirmed",
            "listing_id": dum.id,
            "dish_name": "Hyderabadi Dum Biryani",
            "cuisine": "Hyderabadi",
            "diet_type": "non_veg",
            "price_paise": 35000,
            "meal_slot": "dinner",
            "age_days": 1.0,
        }
    ]
    res = recommend_dishes(
        memory_db,
        RecommendationContext(
            meal_slot="dinner",
            craving_query="aromatic spiced rice biryani",
            limit=4,
            use_embeddings=True,
        ),
        history_override=history,
        bandit_override={},
    )
    assert len(res["items"]) >= 3
    top_dishes = [it["dish"] for it in res["items"]]
    assert any("biryani" in d.lower() for d in top_dishes)


def test_mmr_restaurant_diversity(memory_db):
    res = recommend_dishes(
        memory_db,
        RecommendationContext(meal_slot="lunch", limit=4, use_embeddings=False),
        history_override=[],
        bandit_override={},
    )
    restaurants = {it["restaurant"] for it in res["items"]}
    assert len(restaurants) >= 3


def test_recommender_api_and_vague_query_integration():
    client = TestClient(app)
    s_resp = client.post("/api/sessions", json={"language": "en-IN"})
    assert s_resp.status_code == 200
    sid = s_resp.json()["session_id"]

    rec = client.get(
        "/api/recommendations",
        params={"session_id": sid, "veg_only": "true", "jain": "true", "max_budget": 250, "limit": 4},
    )
    assert rec.status_code == 200
    payload = rec.json()
    assert len(payload["items"]) >= 1
    for it in payload["items"]:
        assert it["reason"]
        assert it["jain_safe"] is True
        assert it["grand_total"] <= 250

    first_item = payload["items"][0]
    ev = client.post(
        "/api/recommendations/event",
        json={
            "session_id": sid,
            "event_type": "view_breakdown",
            "listing_id": first_item["listing_id"],
            "dish_name": first_item["dish"],
        },
    )
    assert ev.status_code == 200
    assert "meal_slot" in ev.json()

    menu = client.get("/api/menu", params={"session_id": sid})
    assert menu.status_code == 200
    menu_data = menu.json()
    assert menu_data["meal_slot"] in ("breakfast", "lunch", "snacks", "dinner")
    assert all("calories" in it and "protein_g" in it for it in menu_data["items"])
    assert all("reason" in it for it in menu_data["picked_for_you"])

    db = SessionLocal()
    try:
        st = default_state(f"test-vague-{uuid.uuid4().hex[:8]}")
        out = run_turn(st, "what should I eat? suggest something high protein", db)
        assert len(out.get("search_results", [])) >= 1
        assert (
            "personalized picks" in out["response_text"].lower()
            or "high protein" in out["response_text"].lower()
            or out["search_results"][0]["dish"].lower() in out["response_text"].lower()
        )
    finally:
        db.close()
