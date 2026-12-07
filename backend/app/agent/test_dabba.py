"""End-to-end and unit tests for Campus Dabba mode."""

from __future__ import annotations

import os
import re
import uuid

import pytest

from app.agent.graph import default_state, run_turn
from app.agent.llm import extract_invite_code, match_drop_point
from app.agent.nodes import assert_no_fee_language
from app.agent.semantic_router import SemanticRouter
from app.db import dabba_repo
from app.db.session import SessionLocal
from app.mcp.swiggy_client import ALLOWED_FOOD_TOOLS
from app.pricing.engine import compute_total


class _FakeRouter:
    """Stub router that tracks whether route() was called."""

    def __init__(self, intent: str = "subscribe_plan", confidence: float = 0.95):
        self.intent = intent
        self.confidence = confidence
        self.calls: list[str] = []

    def route(self, text: str) -> dict:
        self.calls.append(text)
        return {
            "intent": self.intent,
            "confidence": self.confidence,
            "exemplar": text,
        }


def test_dabba_price_is_locked():
    plan = {
        "id": "plan-iitb-lunch-weekly",
        "price_per_meal_paise": 5500,
        "days_per_week": 5,
        "all_inclusive": True,
    }
    res = compute_total(mode="dabba", plan=plan)
    assert res.all_inclusive is True
    assert res.total_paise == 5500 * 5
    assert isinstance(res.total_paise, int)
    assert res.food_paise == 0
    assert res.delivery_paise == 0
    assert res.platform_fee_paise == 0
    assert res.packaging_paise == 0
    assert res.tax_paise == 0
    assert res.coupon_paise == 0
    assert res.included_components is not None
    assert sum(res.included_components.values()) == res.total_paise


def test_dabba_nlg_rejects_fee_amounts():
    # Reassurances without fee amounts are allowed
    assert_no_fee_language("₹275 for 5 lunches — all inclusive, no hidden fees.", "dabba")
    assert_no_fee_language("Zero delivery or platform fee added.", "dabba")

    # Deliberate leakage of fee amounts must fail
    with pytest.raises(AssertionError):
        assert_no_fee_language("Total ₹275 plus ₹17.58 platform fee.", "dabba")
    with pytest.raises(AssertionError):
        assert_no_fee_language("Total ₹275 + 5% GST extra.", "dabba")

    # food_order mode is exempt
    assert_no_fee_language("₹17.58 platform fee", "food_order")


def test_dabba_nlg_reassures():
    db = SessionLocal()
    try:
        state = default_state(f"test-reassure-{uuid.uuid4().hex[:8]}")
        state["mode"] = "dabba"
        router = _FakeRouter(intent="subscribe_plan", confidence=0.95)
        state = run_turn(state, "show weekly dabba plans", db, router=router, dabba_repo=dabba_repo)
        assert "all-inclusive" in state["response_text"].lower() or "no hidden fees" in state["response_text"].lower()
        assert_no_fee_language(state["response_text"], "dabba")
    finally:
        db.close()


class _FakeDabbaRepo:
    """In-memory stub for dabba_repo so flow-control tests never hit Neon."""

    @staticmethod
    def list_plans(campus_zone: str | None = None) -> list[dict]:
        return [
            {
                "id": "plan-fake-lunch",
                "kitchen_id": "k-1",
                "kitchen_name": "Campus Annapurna",
                "campus_zone": campus_zone or "IIT Bombay Hostel Zone",
                "hygiene_badge": "verified",
                "meal_type": "lunch",
                "price_per_meal_paise": 5500,
                "days_per_week": 5,
                "total_paise": 27500,
                "all_inclusive": True,
                "menu_json": {"Mon": ["Dal Tadka + Rice"]},
            }
        ]

    @staticmethod
    def list_drop_points(campus_zone: str | None = None) -> list[dict]:
        return [
            {
                "id": "dp-fake-1",
                "campus_zone": campus_zone or "IIT Bombay Hostel Zone",
                "label": "Hostel Gate 1",
                "window_start": "12:30:00",
                "window_end": "13:00:00",
            }
        ]

    @staticmethod
    def create_subscription(session_id: str, plan_id: str, drop_point_id: str) -> dict:
        return {
            "subscription_id": f"sub-fake-{session_id}",
            "total_paise": 27500,
            "meals_remaining": 5,
            "plan": _FakeDabbaRepo.list_plans()[0],
            "drop_point": _FakeDabbaRepo.list_drop_points()[0],
        }


def test_dabba_never_calls_place_food_order(monkeypatch):
    # Swiggy MCP tool whitelist remains unchanged and never includes checkout/place order
    assert "place_food_order" not in ALLOWED_FOOD_TOOLS
    assert "place_order" not in ALLOWED_FOOD_TOOLS

    async def _forbid_mcp(*args, **kwargs):
        raise AssertionError("Dabba mode must never invoke Swiggy MCP tools")

    monkeypatch.setattr("app.mcp.swiggy_client.call_food_tool", _forbid_mcp)

    db = SessionLocal()
    try:
        sid = f"test-no-mcp-{uuid.uuid4().hex[:8]}"
        state = default_state(sid)
        state["mode"] = "dabba"
        router = _FakeRouter(intent="subscribe_plan", confidence=0.95)
        fake_repo = _FakeDabbaRepo()
        state = run_turn(state, "weekly lunch dabba", db, router=router, dabba_repo=fake_repo)
        state = run_turn(state, "first one", db, router=router, dabba_repo=fake_repo)
        state = run_turn(state, "yes", db, router=router, dabba_repo=fake_repo)
        assert state["dabba_state"]["subscription_id"] == f"sub-fake-{sid}"
        # Confirm it did not populate a food-order cart or food order_id
        assert state["cart"] == []
        assert state["order_placed"] is False
    finally:
        db.close()


def test_dabba_flow_end_to_end():
    db = SessionLocal()
    try:
        sid = f"test-e2e-{uuid.uuid4().hex[:8]}"
        state = default_state(sid)
        state["mode"] = "dabba"

        # 1. List plans
        state = run_turn(
            state,
            "weekly dabba plans dikhao",
            db,
            router=_FakeRouter("subscribe_plan", 0.95),
            dabba_repo=dabba_repo,
        )
        assert len(state["dabba_state"].get("shown_plans", [])) >= 1

        # 2. Select first plan -> triggers pending_dabba_confirmation
        state = run_turn(
            state,
            "1",
            db,
            router=_FakeRouter("subscribe_plan", 0.95),
            dabba_repo=dabba_repo,
        )
        assert state["dabba_state"].get("pending_dabba_confirmation") == "subscribe"

        # 3. Confirm subscription
        state = run_turn(
            state,
            "haan",
            db,
            router=_FakeRouter("subscribe_plan", 0.95),
            dabba_repo=dabba_repo,
        )
        assert state["dabba_state"]["subscription_id"] is not None
        assert state["dabba_state"]["credits_balance_paise"] > 0
        assert dabba_repo.get_subscription(sid)["meals_remaining"] > 0

        # 4. View menu
        state = run_turn(
            state,
            "aaj ka menu dikhao",
            db,
            router=_FakeRouter("view_menu", 0.95),
            dabba_repo=dabba_repo,
        )
        assert "mon" in state["response_text"].lower() or "menu" in state["response_text"].lower()

        # 5. Vote on menu
        state = run_turn(
            state,
            "vote for paneer",
            db,
            router=_FakeRouter("vote_menu", 0.95),
            dabba_repo=dabba_repo,
        )
        assert "vote" in state["response_text"].lower() or "recorded" in state["response_text"].lower()

        # 6. Check credits
        state = run_turn(
            state,
            "kitne credits bache hain",
            db,
            router=_FakeRouter("check_credits", 0.95),
            dabba_repo=dabba_repo,
        )
        assert "credit" in state["response_text"].lower() or "meal" in state["response_text"].lower()

        # 7. Set drop point
        state = run_turn(
            state,
            "drop point hostel gate 1",
            db,
            router=_FakeRouter("set_drop_point", 0.95),
            dabba_repo=dabba_repo,
        )
        assert state["dabba_state"]["drop_point_id"] is not None

        # 8. Create squad via repo and join via turn
        sq = dabba_repo.create_squad(f"{sid}-host", state["dabba_state"]["drop_point_id"])
        state = run_turn(
            state,
            f"join squad {sq['invite_code']}",
            db,
            router=_FakeRouter("join_squad", 0.95),
            dabba_repo=dabba_repo,
        )
        assert state["dabba_state"]["squad_id"] == sq["squad_id"]
    finally:
        db.close()


def test_dabba_confirm_bypass_fires_before_router():
    db = SessionLocal()
    try:
        sid = f"test-bypass-{uuid.uuid4().hex[:8]}"
        state = default_state(sid)
        state["mode"] = "dabba"
        plans = dabba_repo.list_plans()
        dps = dabba_repo.list_drop_points()
        state["dabba_state"]["selected_plan_id"] = plans[0]["id"]
        state["dabba_state"]["drop_point_id"] = dps[0]["id"]
        state["dabba_state"]["pending_dabba_confirmation"] = "subscribe"

        spy_router = _FakeRouter("subscribe_plan", 0.95)
        state = run_turn(state, "yes", db, router=spy_router, dabba_repo=dabba_repo)
        assert spy_router.calls == [], "Confirm bypass must fire before router.route()"
        assert state["dabba_state"]["subscription_id"] is not None
    finally:
        db.close()


def test_dabba_mode_switch_preserves_state():
    db = SessionLocal()
    try:
        sid = f"test-mode-switch-{uuid.uuid4().hex[:8]}"
        state = default_state(sid)
        state["cart"] = [
            {
                "listing_id": 1,
                "dish_id": 1,
                "dish_name": "Veg Biryani",
                "restaurant_name": "Demo Kitchen",
                "platform": "swiggy",
                "quantity": 1,
                "unit_price_paise": 18000,
                "is_veg": True,
                "spice_level": "medium",
            }
        ]
        state["dabba_state"]["selected_plan_id"] = "plan-iitb-lunch-weekly"

        state = run_turn(
            state,
            "dabba mode",
            db,
            router=_FakeRouter("switch_to_dabba", 0.95),
            dabba_repo=dabba_repo,
        )
        assert state["mode"] == "dabba"
        assert len(state["cart"]) == 1
        assert state["dabba_state"]["selected_plan_id"] == "plan-iitb-lunch-weekly"

        state = run_turn(
            state,
            "food order mode",
            db,
            router=_FakeRouter("switch_to_food", 0.95),
            dabba_repo=dabba_repo,
        )
        assert state["mode"] == "food_order"
        assert len(state["cart"]) == 1
        assert state["dabba_state"]["selected_plan_id"] == "plan-iitb-lunch-weekly"
    finally:
        db.close()


def test_dabba_drop_point_validation():
    dps = dabba_repo.list_drop_points()
    assert len(dps) >= 4
    matched = match_drop_point("deliver to hostel gate 1 please", dps)
    assert matched is not None
    assert "hostel gate 1" in matched["label"].lower()

    missing = match_drop_point("deliver to mars colony", dps)
    assert missing is None

    with pytest.raises(ValueError):
        dabba_repo.select_drop_point("nonexistent-session", "dp-does-not-exist")


def test_dabba_squad_invite_code_format():
    dps = dabba_repo.list_drop_points()
    sq = dabba_repo.create_squad(f"test-sq-{uuid.uuid4().hex[:8]}", dps[0]["id"])
    assert re.fullmatch(r"[A-Z0-9]{6}", sq["invite_code"])
    assert extract_invite_code(f"join squad {sq['invite_code'].lower()}") == sq["invite_code"]

    joined = dabba_repo.join_squad(f"test-sq-member-{uuid.uuid4().hex[:8]}", sq["invite_code"])
    assert joined["squad_id"] == sq["squad_id"]
    assert len(joined["members"]) >= 2


def test_dabba_menu_vote_toggle_and_one_per_day():
    plans = dabba_repo.list_plans()
    plan_id = plans[0]["id"]
    menu_res = dabba_repo.get_menu(plan_id)
    # Find a day with at least 2 dishes
    day_dishes = next((v for v in menu_res["menu"].values() if len(v) >= 2), None)
    assert day_dishes is not None
    key_a = dabba_repo._dish_to_item_key(day_dishes[0])
    key_b = dabba_repo._dish_to_item_key(day_dishes[1])
    sid = f"test-vote-{uuid.uuid4().hex[:8]}"

    # 1. Vote for option A
    r1 = dabba_repo.cast_vote(sid, plan_id, None, key_a)
    assert r1["action"] == "voted"
    assert key_a in r1["user_votes"]
    assert key_b not in r1["user_votes"]

    # 2. Voting for option B on the same day replaces A (cannot vote for both)
    r2 = dabba_repo.cast_vote(sid, plan_id, None, key_b)
    assert r2["action"] == "voted"
    assert key_b in r2["user_votes"]
    assert key_a not in r2["user_votes"]

    # 3. Clicking option B again unvotes it
    r3 = dabba_repo.cast_vote(sid, plan_id, None, key_b)
    assert r3["action"] == "unvoted"
    assert key_b not in r3["user_votes"]
