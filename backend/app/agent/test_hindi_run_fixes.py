"""Tests for Fixes 1-3 from Hindi run observations."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.agent.graph import default_state, run_turn
from app.db.models import DietType, Platform, SpiceLevel


def _fake_biryani_listing():
    return SimpleNamespace(
        id=10,
        platform=Platform.swiggy,
        is_available=True,
        item_price_paise=15000,
        delivery_fee_paise=2000,
        platform_fee_paise=500,
        packaging_fee_paise=500,
        tax_paise=750,
        coupon_discount_paise=0,
        delivery_time_minutes=25,
        dish=SimpleNamespace(
            id=10,
            name="Veg Biryani",
            diet_type=DietType.veg,
            spice_level=SpiceLevel.medium,
            restaurant=SimpleNamespace(id=10, name="Shreyas", rating_tenths=43),
        ),
    )


class _FakeDB:
    def get(self, model, pk):
        return _fake_biryani_listing()


class TestFix1AddNOnExistingCartItem:
    @pytest.mark.parametrize("phrase", ["add 4 biryani", "चार बिरयानी ऐड कीजिए", "4 biryani add"])
    def test_add_4_biryani_with_1_in_cart_becomes_5(self, phrase: str):
        state = default_state(language="hi-IN")
        state["current_address"] = "Hostel"
        state["cart"] = [
            {
                "listing_id": 10,
                "platform": "swiggy",
                "dish_name": "Veg Biryani",
                "restaurant_name": "Shreyas",
                "quantity": 1,
                "grand_total_paise": 18750,
                "breakdown": {},
                "person_name": None,
            }
        ]
        s = run_turn(state, phrase, db=_FakeDB())  # type: ignore[arg-type]
        assert len(s["cart"]) == 1
        assert s["cart"][0]["quantity"] == 5
        assert s["search_results"] == []


class TestFix2OneSourceOfTruthUnitPrices:
    def test_search_option_cards_always_show_quantity_1(self, monkeypatch):
        from app.pricing.engine import calculate_total
        import app.agent.nodes as nodes_mod

        captured_reqs = []

        def fake_search(req, db, **kwargs):
            captured_reqs.append(req)
            return ([calculate_total(_fake_biryani_listing(), req.quantity)], [])

        monkeypatch.setattr(nodes_mod, "search_and_rank", fake_search)
        s = run_turn(default_state(language="en-IN"), "4 veg biryani", db=None)  # type: ignore[arg-type]
        assert captured_reqs[0].quantity == 1
        assert s["search_results"][0]["quantity"] == 1
        assert s["current_quantity"] == 4


class TestFix3AddressOnlyFromKnownList:
    def test_food_phrase_does_not_set_pending_address(self, monkeypatch):
        from app.pricing.engine import calculate_total
        import app.agent.nodes as nodes_mod

        bp = calculate_total(_fake_biryani_listing(), 1)
        monkeypatch.setattr(nodes_mod, "search_and_rank", lambda *a, **kw: ([bp], []))

        state = default_state(language="hi-IN")
        state["pending_question"] = {
            "type": "address",
            "resume_intent": "add_to_cart",
            "resume_index": 0,
        }
        s = run_turn(state, "veg biryani ke liye", db=None)  # type: ignore[arg-type]
        assert s["current_address"] is None
        assert s["pending_question"] is not None

    def test_corrupted_food_address_in_state_is_repaired(self):
        state = default_state(language="hi-IN")
        state["current_address"] = "वेस्ट बिरयानी के लिए"
        s = run_turn(state, "hello", db=None)  # type: ignore[arg-type]
        assert s["current_address"] is None

    def test_address_switch_hostel_to_office_even_if_llm_omits_address(self, monkeypatch):
        from app.agent.llm import IntentResult
        import app.agent.graph as graph_mod

        # Simulate an LLM returning confirm_order without extracting address="Office"/"Hostel"
        monkeypatch.setattr(
            graph_mod,
            "node_extract_intent",
            lambda state, db: {"_intent": IntentResult(intent="confirm_order"), "_allergy": False},
        )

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
        state["pending_question"] = {"type": "address", "resume_intent": "confirm_order"}

        s1 = run_turn(state, "hostel", db=None)  # type: ignore[arg-type]
        assert s1["pending_question"]["type"] == "confirm_address"
        assert s1["pending_question"]["address"] == "Hostel"
        assert "Hostel" in s1["response_text"]

        s2 = run_turn(s1, "office", db=None)  # type: ignore[arg-type]
        assert s2["pending_question"]["type"] == "confirm_address"
        assert s2["pending_question"]["address"] == "Office"
        assert "Office" in s2["response_text"]
