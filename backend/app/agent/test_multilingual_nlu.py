"""Tests for Option 1 (Groq JSON-mode NLU) and Option 2 (FastEmbed offline semantic fallback)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import httpx

import app.agent.llm as llm_mod
import app.agent.semantic_nlu as sem_mod


def _ctx(**overrides):
    base = {
        "pending_confirmation": False,
        "pending_question": None,
        "search_results": [],
        "cart": [],
        "current_address": None,
        "turn_history": [],
    }
    base.update(overrides)
    return SimpleNamespace(**base)


class TestOption1GroqJsonNlu:
    def test_auto_provider_resolves_groq_when_key_set(self, monkeypatch):
        monkeypatch.setattr(llm_mod.settings, "llm_provider", "auto")
        monkeypatch.setattr(llm_mod.settings, "groq_api_key", "gsk_test_key")
        assert llm_mod._resolve_llm_provider() == "groq"

        monkeypatch.setattr(llm_mod.settings, "groq_api_key", "")
        assert llm_mod._resolve_llm_provider() == "none"

    def test_groq_extracts_marathi_search_with_context(self, monkeypatch):
        captured: dict = {}

        class FakeResp:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {
                                        "intent": "search",
                                        "dish_name": "veg biryani",
                                        "quantity": 1,
                                        "prefer_veg": True,
                                        "budget_rupees": 200,
                                        "is_confirmation": False,
                                        "is_cancellation": False,
                                        "confidence": 0.96,
                                    }
                                )
                            }
                        }
                    ]
                }

        def fake_post(url, headers=None, json=None, timeout=None):
            captured["url"] = url
            captured["payload"] = json
            return FakeResp()

        monkeypatch.setattr(llm_mod.settings, "llm_provider", "groq")
        monkeypatch.setattr(llm_mod.settings, "groq_api_key", "gsk_test_key")
        monkeypatch.setattr(httpx, "post", fake_post)

        ctx = _ctx(
            current_address="Hostel",
            cart=[{"quantity": 1, "dish_name": "Masala Dosa"}],
        )
        res = llm_mod.extract_intent("मला २०० रुपयांच्या आत व्हेज बिर्याणी हवी आहे", ctx)

        assert res.intent == "search"
        assert res.dish_name == "veg biryani"
        assert res.budget_rupees == 200
        assert res.prefer_veg is True
        assert res.debug_note == "llm:groq"
        assert "Session Context" in captured["payload"]["messages"][-1]["content"]
        assert "Masala Dosa" in captured["payload"]["messages"][-1]["content"]

    def test_marathi_confirm_order_not_overwritten_by_english_guard(self, monkeypatch):
        class FakeResp:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {
                                        "intent": "confirm_order",
                                        "is_confirmation": True,
                                        "confidence": 0.95,
                                    }
                                )
                            }
                        }
                    ]
                }

        monkeypatch.setattr(llm_mod.settings, "llm_provider", "groq")
        monkeypatch.setattr(llm_mod.settings, "groq_api_key", "gsk_test_key")
        monkeypatch.setattr(httpx, "post", lambda *a, **kw: FakeResp())

        res = llm_mod.extract_intent("ऑर्डर कन्फर्म करा", _ctx())
        assert res.intent == "confirm_order"
        assert res.is_confirmation is True

    def test_groq_error_falls_back_to_rule_based(self, monkeypatch):
        def boom(*a, **kw):
            raise RuntimeError("network down")

        monkeypatch.setattr(llm_mod.settings, "llm_provider", "groq")
        monkeypatch.setattr(llm_mod.settings, "groq_api_key", "gsk_test_key")
        monkeypatch.setattr(httpx, "post", boom)

        res = llm_mod.extract_intent("veg biryani under 200", _ctx())
        assert res.intent == "search"
        assert "biryani" in (res.dish_name or "")
        assert "rule_fallback" in res.debug_note

    def test_sarvam_uses_official_sdk_chat_completions(self, monkeypatch):
        import sarvamai

        captured: dict = {}

        class FakeSarvamAI:
            def __init__(self, api_subscription_key: str):
                captured["key"] = api_subscription_key
                self.chat = SimpleNamespace(completions=self._completions)

            def _completions(self, **kwargs):
                captured["kwargs"] = kwargs
                return SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            message=SimpleNamespace(
                                content=json.dumps(
                                    {
                                        "intent": "search",
                                        "dish_name": "masala dosa",
                                        "quantity": 1,
                                        "confidence": 0.94,
                                    }
                                )
                            )
                        )
                    ]
                )

        monkeypatch.setattr(llm_mod.settings, "llm_provider", "sarvam")
        monkeypatch.setattr(llm_mod.settings, "sarvam_api_key", "sarvam_test_key")
        monkeypatch.setattr(sarvamai, "SarvamAI", FakeSarvamAI)

        res = llm_mod.extract_intent("mala masala dosa hava aahe", _ctx())
        assert captured["key"] == "sarvam_test_key"
        assert captured["kwargs"]["model"] == "sarvam-105b-conversations"
        assert res.intent == "search"
        assert res.dish_name == "masala dosa"
        assert res.debug_note == "llm:sarvam"


class TestGroundedVerbalizer:
    def test_natural_format_results_has_no_emojis_and_includes_total_eta(self, monkeypatch):
        from app.agent.graph import default_state
        from app.agent.nodes import _format_results

        monkeypatch.setattr(llm_mod.settings, "llm_provider", "none")
        state = default_state(language="en-IN")
        state["current_dish"] = "masala dosa"
        results = [
            {
                "restaurant": "Dosa Delight",
                "dish": "Masala Dosa",
                "platform": "swiggy",
                "grand_total": 149.0,
                "delivery_time_minutes": 25,
                "rating": 4.6,
            }
        ]
        reply = _format_results(results, state)
        assert "1️⃣" not in reply and "🍽" not in reply
        assert "Dosa Delight" in reply
        assert "₹149" in reply
        assert "25 minutes" in reply

    def test_groq_verbalizer_uses_grounded_reply_and_guards_hallucinated_price(self, monkeypatch):
        monkeypatch.setattr(llm_mod.settings, "llm_provider", "groq")
        monkeypatch.setattr(llm_mod.settings, "groq_api_key", "gsk_test_key")

        results = [
            {
                "restaurant": "Dosa Delight",
                "dish": "Masala Dosa",
                "platform": "swiggy",
                "grand_total": 149.0,
                "delivery_time_minutes": 25,
                "rating": 4.6,
            }
        ]

        class GoodResp:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "choices": [
                        {
                            "message": {
                                "content": "Dosa Delight has Masala Dosa for ₹149 total in about 25 minutes. Want me to add it?"
                            }
                        }
                    ]
                }

        monkeypatch.setattr(httpx, "post", lambda *a, **kw: GoodResp())
        out = llm_mod.verbalize_search_reply("masala dosa", results, "en-IN", "fallback")
        assert "₹149" in out and out != "fallback"

        class BadPriceResp:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "choices": [
                        {
                            "message": {
                                "content": "Dosa Delight has Masala Dosa for ₹999 total."
                            }
                        }
                    ]
                }

        monkeypatch.setattr(httpx, "post", lambda *a, **kw: BadPriceResp())
        out_bad = llm_mod.verbalize_search_reply("masala dosa", results, "en-IN", "fallback")
        assert out_bad == "fallback"

    def test_more_options_lists_other_options_instead_of_adding(self, monkeypatch):
        from app.agent.graph import default_state, run_turn
        from app.agent.semantic_router import SemanticRouter
        from app.agent.test_nlu_accuracy import _InMemoryVectorStore, _StubEmbedder

        monkeypatch.setattr(llm_mod.settings, "llm_provider", "none")
        store = _InMemoryVectorStore(
            fixed_neighbors=[{"intent": "list_options", "language": "en", "text": "more options", "similarity": 0.95}] * 5
        )
        router = SemanticRouter(store=store, embedder=_StubEmbedder())
        state = default_state(language="en-IN")
        state["search_results"] = [
            {"restaurant": "Dosa Delight", "dish": "Masala Dosa", "grand_total": 149.0, "delivery_time_minutes": 25},
            {"restaurant": "Udupi Sagar", "dish": "Masala Dosa", "grand_total": 165.0, "delivery_time_minutes": 20},
            {"restaurant": "Vaishali", "dish": "Masala Dosa", "grand_total": 180.0, "delivery_time_minutes": 30},
        ]
        s = run_turn(state, "more optionns", db=None, router=router)  # type: ignore[arg-type]
        assert "Udupi Sagar" in s["response_text"]
        assert "Vaishali" in s["response_text"]
        assert "Deliver to Hostel?" not in s["response_text"]

    def test_bare_confirm_triggers_readback_in_both_groq_and_rule_mode(self, monkeypatch):
        from app.agent.graph import default_state, run_turn
        from app.agent.semantic_router import SemanticRouter
        from app.agent.test_nlu_accuracy import _InMemoryVectorStore, _StubEmbedder

        monkeypatch.setattr(llm_mod.settings, "llm_provider", "none")
        store = _InMemoryVectorStore(
            fixed_neighbors=[{"intent": "confirm_order", "language": "en", "text": "confirm", "similarity": 0.95}] * 5
        )
        router = SemanticRouter(store=store, embedder=_StubEmbedder())
        state = default_state(language="en-IN")
        state["current_address"] = "Hostel"
        state["cart"] = [
            {
                "listing_id": 10,
                "platform": "swiggy",
                "dish_name": "Paneer Frankie",
                "restaurant_name": "Rolls & Wraps",
                "quantity": 1,
                "grand_total_paise": 12200,
            }
        ]
        s = run_turn(state, "confirm", db=None, router=router)  # type: ignore[arg-type]
        assert s["pending_confirmation"] is True
        assert "Paneer Frankie" in s["response_text"]


class TestOption2FastEmbedFallback:
    def test_semantic_fallback_rescues_unknown_rule_utterance(self, monkeypatch):
        monkeypatch.setattr(llm_mod.settings, "llm_provider", "none")
        monkeypatch.setattr(sem_mod, "predict_semantic_intent", lambda text: ("read_cart", 0.84))

        res = llm_mod.extract_intent("kya kya dala hai abhi tak", _ctx())
        assert res.intent == "read_cart"
        assert res.confidence == 0.84
        assert res.debug_note == "fastembed_semantic_fallback"

    def test_semantic_matcher_graceful_when_model_unavailable(self, monkeypatch):
        matcher = sem_mod.SemanticIntentMatcher()
        matcher._load_failed = True
        assert matcher.predict("anything here") is None
