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
