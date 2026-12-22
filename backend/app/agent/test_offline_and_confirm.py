"""Regressions: offline (SQLite) mode and order-confirmation safety."""

import pytest

from app.agent.llm import _is_cancel, _is_confirm, _is_weak_confirm
from app.db.postgres import PostgresRequired, require_postgres


@pytest.mark.parametrize("text", ["hi", "Hi"])
def test_greeting_is_not_cancel(text):
    assert not _is_cancel(text)


@pytest.mark.parametrize("text", ["no", "nahi", "nhi", "cancel", "stop", "नको"])
def test_cancel_words_still_cancel(text):
    assert _is_cancel(text)


@pytest.mark.parametrize("text", ["okay", "ok sure", "Sure.", "hmm okay"])
def test_weak_confirm(text):
    assert _is_weak_confirm(text)


@pytest.mark.parametrize("text", ["yes", "okay confirm order", "haan", "हाँ"])
def test_explicit_confirm_is_not_weak(text):
    assert _is_confirm(text) and not _is_weak_confirm(text)


@pytest.mark.parametrize("url", ["", "sqlite:///./mealmate.db"])
def test_sqlite_fails_fast(url):
    with pytest.raises(PostgresRequired):
        require_postgres(url)


@pytest.mark.parametrize("reply", ["add it", "yes", "haan", "होय", "isko add karo"])
def test_accepting_the_offer_then_ordering(reply):
    """Search, accept the offer, give an address, confirm: one item, one demo order."""
    import uuid

    from app.agent.graph import default_state, run_turn
    from app.db.models import ConversationSession, SessionStatus
    from app.db.session import SessionLocal

    sid = f"accept-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        db.add(ConversationSession(id=sid, language="en-IN", status=SessionStatus.active, state_json="{}"))
        db.commit()
        state = default_state(session_id=sid)
        for text in ["veg biryani under 200", reply, "yes"]:
            state = run_turn(state, text, db)
        assert [c["quantity"] for c in state["cart"]] == [1]
        state = run_turn(state, "confirm order", db)
        assert state["pending_confirmation"] and not state["order_placed"]
        state = run_turn(state, "okay sure", db)
        assert not state["order_placed"]
        state = run_turn(state, "yes", db)
        assert state["order_placed"] and state["order_id"]


@pytest.mark.parametrize("text,dish", [("remove one", ""), ("remove one veg biryani", "veg biryani")])
def test_remove_one_is_a_quantity_change(text, dish):
    from app.agent.llm import ConversationContext, _rule_based_extract

    result = _rule_based_extract(text, ConversationContext(session_id="x", turn_history=[]))
    assert (result.intent, result.remove_dish) == ("remove_one", dish)
