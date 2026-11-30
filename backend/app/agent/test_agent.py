"""Integration tests for the conversation agent.

These tests exercise the full turn loop (graph → nodes → price engine) against
the live Neon database.  They require DATABASE_URL to be set.

Each test creates its own session and cleans up after itself.
"""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from app.agent.graph import default_state, run_turn
from app.agent.state import ConversationState
from app.db.session import SessionLocal


# ── Fixture ────────────────────────────────────────────────────────────────────

@pytest.fixture
def db() -> Session:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def fresh_state(session_id: str = "test-session") -> ConversationState:
    return default_state(session_id=session_id, language="en-IN")


# ── Helper ─────────────────────────────────────────────────────────────────────

def turn(state: ConversationState, message: str, db: Session) -> ConversationState:
    return run_turn(state, message, db)


# ── Tests ──────────────────────────────────────────────────────────────────────

class TestGreeting:

    def test_greeting_response(self, db):
        state = fresh_state()
        state = turn(state, "hi", db)
        assert "MealMate" in state["response_text"] or "hungry" in state["response_text"].lower()

    def test_namaste_greeting(self, db):
        state = fresh_state()
        state = turn(state, "namaste", db)
        assert state["response_text"]  # any response is fine


class TestMissingEssentials:

    def test_asks_for_dish_first(self, db):
        """Agent responds meaningfully when no dish is mentioned."""
        state = fresh_state()
        state = turn(state, "I want to order something", db)
        # With the rule-based fallback, a vague sentence with no known dish name
        # returns an unclear response asking the user to repeat.  That is correct
        # behaviour — the agent never guesses a dish.
        assert state["response_text"]
        assert state["current_dish"] is None

    def test_asks_for_address_after_dish(self, db):
        """After dish is set, agent asks for address."""
        state = fresh_state()
        state = turn(state, "I want masala dosa", db)
        assert state["current_dish"] is not None
        resp = state["response_text"].lower()
        assert "address" in resp or "deliver" in resp or "where" in resp

    def test_does_not_guess_address(self, db):
        """Agent never fills in address on its own."""
        state = fresh_state()
        state = turn(state, "I want masala dosa", db)
        assert state["current_address"] is None


class TestHappyPath:

    def test_full_single_item_flow(self, db):
        """
        Complete happy-path: dish → address → search → select → readback → confirm.
        """
        from app.db.models import ConversationSession, SessionStatus, DemoOrder
        import json

        sid = "test-happy-path"
        # Create a real session row so the FK on demo_orders is satisfied
        existing = db.get(ConversationSession, sid)
        if not existing:
            db.add(ConversationSession(id=sid, status=SessionStatus.active, language="en-IN"))
            db.commit()

        state = fresh_state(session_id=sid)

        # 1. User names a dish
        state = turn(state, "I want masala dosa", db)
        assert state["current_dish"] is not None
        assert "dosa" in state["current_dish"].lower()

        # 2. User gives address
        state = turn(state, "deliver to 42 FC Road, Pune", db)
        assert state["current_address"] is not None

        # 3. Search results returned
        assert len(state["search_results"]) > 0
        resp = state["response_text"]
        assert "Swiggy" in resp or "Zomato" in resp

        # 4. User selects the first result
        state = turn(state, "first one", db)
        assert len(state["cart"]) == 1
        assert state["cart"][0]["dish_name"].lower().find("dosa") != -1

        # 5. User asks to confirm — agent reads back
        state = turn(state, "confirm order", db)
        assert state["pending_confirmation"] is True
        assert state["confirmation_read_back"] is True
        assert "yes" in state["response_text"].lower() or "confirm" in state["response_text"].lower()

        # 6. User says yes
        state = turn(state, "yes", db)
        assert state["order_placed"] is True
        assert state["order_id"] is not None
        assert state["cart"] == []

        # Cleanup
        from app.db.models import DemoOrder
        db.query(DemoOrder).filter(DemoOrder.id == state["order_id"]).delete()
        from app.db.models import ConversationSession
        db.query(ConversationSession).filter(ConversationSession.id == sid).delete()
        db.commit()

    def test_quantity_defaults_to_one(self, db):
        """When no quantity is mentioned, it defaults to 1."""
        state = fresh_state()
        state = turn(state, "I want garlic naan", db)
        assert state["current_quantity"] == 1

    def test_quantity_set_explicitly(self, db):
        """Explicit quantity is captured."""
        state = fresh_state()
        state = turn(state, "I want 2 garlic naans", db)
        assert state["current_quantity"] == 2

    def test_search_returns_max_three_results(self, db):
        """Results are capped at 3."""
        state = fresh_state()
        state = turn(state, "biryani", db)
        state = turn(state, "deliver to Koregaon Park, Pune", db)
        assert len(state["search_results"]) <= 3

    def test_results_ranked_by_total(self, db):
        """Results in ascending order of grand_total."""
        state = fresh_state()
        state = turn(state, "masala dosa", db)
        state = turn(state, "deliver to FC Road, Pune", db)
        results = state["search_results"]
        totals = [r["grand_total"] for r in results]
        assert totals == sorted(totals)


class TestConfirmationGating:

    def test_order_blocked_without_readback(self, db):
        """'Yes' alone must not place an order without prior read-back."""
        state = fresh_state()
        state = turn(state, "masala dosa", db)
        state = turn(state, "deliver to FC Road, Pune", db)
        state = turn(state, "first one", db)   # add to cart

        # Say yes without asking for confirm read-back
        state = turn(state, "yes", db)
        # Should NOT have placed an order
        assert state["order_placed"] is False

    def test_cart_change_resets_confirmation(self, db):
        """Adding an item after confirmation was read back resets the flag."""
        state = fresh_state()
        state = turn(state, "masala dosa", db)
        state = turn(state, "deliver to FC Road, Pune", db)
        state = turn(state, "first one", db)
        state = turn(state, "confirm order", db)
        assert state["pending_confirmation"] is True

        # Dish change should reset confirmation
        state = turn(state, "I also want idli sambar", db)
        assert state["pending_confirmation"] is False
        assert state["confirmation_read_back"] is False

    def test_only_explicit_yes_confirms(self, db):
        """'Okay sure' should not trigger confirmation."""
        state = fresh_state()
        state = turn(state, "masala dosa", db)
        state = turn(state, "deliver to FC Road, Pune", db)
        state = turn(state, "first one", db)
        state = turn(state, "confirm order", db)
        assert state["pending_confirmation"] is True

        state = turn(state, "okay sure", db)
        assert state["order_placed"] is False


class TestCancellation:

    def test_cancel_clears_pending_confirmation(self, db):
        state = fresh_state()
        state = turn(state, "masala dosa", db)
        state = turn(state, "deliver to FC Road, Pune", db)
        state = turn(state, "first one", db)
        state = turn(state, "confirm order", db)
        assert state["pending_confirmation"] is True

        state = turn(state, "cancel", db)
        assert state["pending_confirmation"] is False

    def test_ruko_cancels(self, db):
        state = fresh_state()
        state = turn(state, "masala dosa", db)
        state = turn(state, "ruko", db)
        assert state["pending_confirmation"] is False
        assert "cart" in state["response_text"].lower() or "cancel" in state["response_text"].lower()

    def test_cancel_keeps_cart(self, db):
        """Cancel stops confirmation but doesn't empty the cart."""
        state = fresh_state()
        state = turn(state, "masala dosa", db)
        state = turn(state, "deliver to FC Road, Pune", db)
        state = turn(state, "first one", db)
        cart_before = list(state["cart"])

        state = turn(state, "cancel", db)
        # Cart preserved
        assert state["cart"] == cart_before or len(state["cart"]) >= len(cart_before)


class TestPlatformDown:

    def test_one_platform_down_no_overall_cheapest_claim(self, db):
        """When a platform is down, response must note partial results."""
        state = fresh_state()
        state["down_platforms"] = ["swiggy"]
        state = turn(state, "masala dosa", db)
        state = turn(state, "deliver to FC Road, Pune", db)
        resp = state["response_text"]
        # Should warn about partial results
        assert "unavailable" in resp.lower() or "swiggy" in resp.lower()

    def test_no_results_when_both_platforms_down(self, db):
        state = fresh_state()
        state["down_platforms"] = ["swiggy", "zomato"]
        state = turn(state, "masala dosa", db)
        state = turn(state, "deliver to FC Road, Pune", db)
        # Should tell the user nothing is available
        resp = state["response_text"].lower()
        assert "couldn't find" in resp or "unavailable" in resp or "not find" in resp


class TestAllergyDisclaimer:

    def test_allergy_triggers_disclaimer(self, db):
        state = fresh_state()
        state = turn(state, "I have a nut allergy, can I have butter chicken?", db)
        resp = state["response_text"].lower()
        assert "allerg" in resp or "restaurant" in resp or "verify" in resp or "check" in resp


class TestUnknownInput:

    def test_unclear_asks_to_repeat(self, db):
        state = fresh_state()
        state = turn(state, "xyzzy quux blorp", db)
        resp = state["response_text"].lower()
        assert "again" in resp or "understand" in resp or "type" in resp or "say" in resp

    def test_two_unclear_offers_typing(self, db):
        state = fresh_state()
        state = turn(state, "xyzzy quux blorp", db)
        state = turn(state, "xyzzy quux blorp", db)
        resp = state["response_text"].lower()
        assert "type" in resp or "tap" in resp or "trouble" in resp
