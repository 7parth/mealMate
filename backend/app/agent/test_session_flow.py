"""Tests for session persistence, address-last flow, pending questions, fuzzy address, and loop recovery."""

from __future__ import annotations

import pytest

from app.agent.graph import default_state, run_turn
from app.agent.llm import ConversationContext, _extract_address, _rule_based_extract


class TestFixASessionState:
    def test_three_turns_preserve_session_state(self):
        state = default_state(session_id="sess-123", language="en-IN")
        state["search_results"] = [
            {
                "listing_id": 1,
                "platform": "swiggy",
                "dish": "Veg Biryani",
                "restaurant": "Shreyas",
                "grand_total": 180.0,
                "delivery_time_minutes": 25,
                "rating": 4.3,
            }
        ]
        state["current_dish"] = "veg biryani"

        # Turn 1: vague input keeps search_results & session_id
        s1 = run_turn(state, "food food", db=None)  # type: ignore[arg-type]
        assert s1["session_id"] == "sess-123"
        assert len(s1["search_results"]) == 1

        # Turn 2: budget update preserves search_results & current_dish
        s2 = run_turn(s1, "what's in my order?", db=None)  # type: ignore[arg-type]
        assert s2["session_id"] == "sess-123"
        assert s2["current_dish"] == "veg biryani"
        assert len(s2["search_results"]) == 1

        # Turn 3: chit-chat keeps dish and options
        s3 = run_turn(s2, "sorry", db=None)  # type: ignore[arg-type]
        assert s3["session_id"] == "sess-123"
        assert s3["current_dish"] == "veg biryani"
        assert len(s3["search_results"]) == 1


class TestFixBAddressLast:
    def test_mala_ek_biryani_have_searches_without_asking_address(self, monkeypatch):
        from app.pricing.engine import PriceBreakdown
        from app.db.models import DietType, Platform, SpiceLevel
        import app.agent.nodes as nodes_mod

        fake_bp = PriceBreakdown(
            listing_id=1,
            platform=Platform.swiggy,
            dish_id=1,
            dish_name="Veg Biryani",
            restaurant_id=1,
            restaurant_name="Shreyas",
            quantity=1,
            diet_type=DietType.veg,
            spice_level=SpiceLevel.medium,
            delivery_time_minutes=25,
            rating_tenths=43,
            item_price_paise=15000,
            items_total_paise=15000,
            delivery_fee_paise=2000,
            platform_fee_paise=500,
            packaging_fee_paise=500,
            tax_paise=750,
            coupon_discount_paise=0,
            grand_total_paise=18750,
        )
        monkeypatch.setattr(nodes_mod, "search_and_rank", lambda *a, **kw: ([fake_bp], []))

        state = default_state(session_id="sess-b", language="mr-IN")
        updated = run_turn(state, "Mala ek biryani have", db=None)  # type: ignore[arg-type]
        assert len(updated["search_results"]) == 1
        assert updated["current_address"] is None
        assert "पत्ता" not in updated["response_text"]
        assert "address" not in updated["response_text"].lower()


class TestFixCPendingQuestionsAndFixEFuzzyAddress:
    def test_select_option_asks_address_then_resumes_add_to_cart(self, monkeypatch):
        from types import SimpleNamespace
        from app.db.models import DietType, Platform, SpiceLevel
        import app.agent.nodes as nodes_mod

        fake_listing = SimpleNamespace(
            id=1,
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
                id=1,
                name="Veg Biryani",
                diet_type=DietType.veg,
                spice_level=SpiceLevel.medium,
                restaurant=SimpleNamespace(id=1, name="Shreyas", rating_tenths=43),
            ),
        )

        class FakeDB:
            def get(self, model, pk):
                return fake_listing

        state = default_state(session_id="sess-c", language="en-IN")
        state["current_dish"] = "veg biryani"
        state["search_results"] = [
            {
                "listing_id": 1,
                "platform": "swiggy",
                "dish": "Veg Biryani",
                "restaurant": "Shreyas",
                "grand_total": 187.5,
                "delivery_time_minutes": 25,
                "rating": 4.3,
            }
        ]

        # Step 1: select option 1 -> asks address, stores pending_question
        s1 = run_turn(state, "first", db=FakeDB())  # type: ignore[arg-type]
        assert s1["pending_question"] is not None
        assert s1["pending_question"]["type"] == "address"
        assert "Deliver to Hostel?" in s1["response_text"]
        assert s1["cart"] == []

        # Chit-chat while pending_question is active -> short reminder, state unchanged
        s_chat = run_turn(s1, "I am mean", db=FakeDB())  # type: ignore[arg-type]
        assert s_chat["pending_question"] == s1["pending_question"]
        assert "still waiting for your delivery address" in s_chat["response_text"].lower()

        # Step 2: reply "hostel" -> asks "Deliver to Hostel? Say yes, or choose another."
        s2_confirm = run_turn(s_chat, "hostel", db=FakeDB())  # type: ignore[arg-type]
        assert s2_confirm["pending_question"]["type"] == "confirm_address"
        assert "Deliver to Hostel?" in s2_confirm["response_text"]

        # Step 2b: reply "yes" -> sets address AND resumes add_to_cart
        s2 = run_turn(s2_confirm, "yes", db=FakeDB())  # type: ignore[arg-type]
        assert s2["current_address"] == "Hostel"
        assert s2["pending_question"] is None
        assert len(s2["cart"]) == 1
        assert s2["cart"][0]["dish_name"] == "Veg Biryani"

        # Step 3: same session -> address is NOT asked again on checkout readback
        s3 = run_turn(s2, "confirm order", db=FakeDB())  # type: ignore[arg-type]
        assert s3["pending_confirmation"] is True
        assert "Hostel" in s3["response_text"]
        assert s3["pending_question"] is None

    @pytest.mark.parametrize("variant", ["hostile", "hostal", "hosel", "होस्टेल", "हॉस्टेल"])
    def test_fuzzy_address_aliases_resolve_to_hostel(self, variant: str):
        assert _extract_address(variant) == "Hostel"

    @pytest.mark.parametrize("variant", ["ghar", "ghari", "घर"])
    def test_fuzzy_address_aliases_resolve_to_home(self, variant: str):
        assert _extract_address(variant) == "Home"


class TestFixGNoDeadEndLoops:
    def test_three_misheard_replies_offer_buttons_and_preserve_cart(self):
        state = default_state(session_id="sess-g", language="en-IN")
        state["cart"] = [
            {
                "listing_id": 1,
                "platform": "swiggy",
                "dish_name": "Veg Biryani",
                "restaurant_name": "Shreyas",
                "quantity": 1,
                "grand_total_paise": 18750,
                "breakdown": {},
                "person_name": None,
            }
        ]
        s1 = run_turn(state, "Kitna picture ke video actress", db=None)  # type: ignore[arg-type]
        assert s1["unclear_count"] == 1
        assert "I heard" in s1["response_text"]

        s2 = run_turn(s1, "zzzzz qqqqq", db=None)  # type: ignore[arg-type]
        assert s2["unclear_count"] == 2
        assert "tap one of the buttons" in s2["response_text"]

        s3 = run_turn(s2, "blabla xyz", db=None)  # type: ignore[arg-type]
        assert s3["unclear_count"] == 0
        assert s3["pending_question"] is None
        assert len(s3["cart"]) == 1  # cart preserved


