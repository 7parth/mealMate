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

