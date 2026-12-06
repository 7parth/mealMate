"""Evaluation gate and unit tests for the SemanticRouter + NeonVectorStore NLU pipeline."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from app.agent.graph import default_state, run_turn
from app.agent.semantic_router import SemanticRouter
from app.db.vector_store_base import VectorStoreBase
from app.lang.normalize import VERB_FRAMES, normalize_code_mixed

LANG_DIR = Path(__file__).resolve().parents[1] / "lang"
EXEMPLARS_PATH = LANG_DIR / "exemplars.json"
EVAL_SET_PATH = Path(__file__).resolve().parent / "eval_set.json"


class _InMemoryVectorStore(VectorStoreBase):
    """Lightweight test double implementing VectorStoreBase for unit tests."""

    def __init__(self, fixed_neighbors: list[dict] | None = None) -> None:
        self._rows: list[dict] = []
        self._fixed = fixed_neighbors

    def add_exemplar(self, text: str, intent: str, language: str, embedding: list[float]) -> None:
        self._rows.append({"text": text, "intent": intent, "language": language, "embedding": embedding})

    def search_similar(self, embedding: list[float], k: int = 5, language: str | None = None) -> list[dict]:
        if self._fixed is not None:
            return self._fixed[:k]
        return self._rows[:k]

    def get_exemplar_by_id(self, exemplar_id: int) -> dict | None:
        if 0 <= exemplar_id < len(self._rows):
            return self._rows[exemplar_id]
        return None

    def count(self) -> int:
        return len(self._rows)


class _StubEmbedder:
    def embed(self, texts: list[str]):
        for _ in texts:
            yield [1.0] + [0.0] * 383


def test_exemplars_and_eval_set_coverage():
    with open(EXEMPLARS_PATH, "r", encoding="utf-8") as f:
        exemplars = json.load(f)
    intent_counts = Counter(e["intent"] for e in exemplars)
    assert len(intent_counts) >= 15
    for intent, cnt in intent_counts.items():
        assert cnt >= 15, f"Intent {intent} has only {cnt} exemplars"

    with open(EVAL_SET_PATH, "r", encoding="utf-8") as f:
        eval_items = json.load(f)
    lang_counts = Counter(e["language"] for e in eval_items)
    for lang in ("en", "hi", "mr", "hinglish", "marathlish"):
        assert lang_counts[lang] >= 50, f"Language {lang} has only {lang_counts[lang]} eval utterances"


def test_normalize_code_mixed_verb_frames():
    assert len(VERB_FRAMES) >= 7
    assert normalize_code_mixed("kal ka khana book karna hai") == "kal ka khana book hai"
    assert normalize_code_mixed("masala dosa ghyaycha aahe") == "masala dosa want"
    assert normalize_code_mixed("biryani hata do cart se") == "biryani remove cart se"
    assert normalize_code_mixed("4 biryani add kar do") == "4 biryani add do"


def test_semantic_router_confidence_penalizes_disagreement():
    agreeing = _InMemoryVectorStore(
        fixed_neighbors=[
            {"intent": "search", "language": "en", "text": "a", "similarity": 0.92},
            {"intent": "search", "language": "hi", "text": "b", "similarity": 0.90},
            {"intent": "search", "language": "mr", "text": "c", "similarity": 0.88},
            {"intent": "search", "language": "hinglish", "text": "d", "similarity": 0.87},
            {"intent": "search", "language": "marathlish", "text": "e", "similarity": 0.86},
        ]
    )
    r_high = SemanticRouter(store=agreeing, embedder=_StubEmbedder()).route("veg biryani", k=5)
    assert r_high["intent"] == "search"
    assert r_high["confidence"] == pytest.approx(0.92, abs=1e-4)

    split = _InMemoryVectorStore(
        fixed_neighbors=[
            {"intent": "search", "language": "en", "text": "a", "similarity": 0.92},
            {"intent": "add_to_cart", "language": "en", "text": "b", "similarity": 0.89},
            {"intent": "list_options", "language": "en", "text": "c", "similarity": 0.85},
            {"intent": "search", "language": "hi", "text": "d", "similarity": 0.82},
            {"intent": "vague_query", "language": "en", "text": "e", "similarity": 0.80},
        ]
    )
    r_split = SemanticRouter(store=split, embedder=_StubEmbedder()).route("something", k=5)
    assert r_split["confidence"] == pytest.approx(0.92 * 0.4, abs=1e-4)


def test_graph_three_tier_confidence_routing():
    # Tier 1 (>= 0.85): executes intent directly
    high_store = _InMemoryVectorStore(
        fixed_neighbors=[{"intent": "greeting", "language": "en", "text": "hi", "similarity": 0.95}] * 5
    )
    high_router = SemanticRouter(store=high_store, embedder=_StubEmbedder())
    s1 = run_turn(default_state("en-IN"), "hello there", db=None, router=high_router)  # type: ignore[arg-type]
    assert s1["pending_question"] is None
    assert "MealMate" in s1["response_text"] or "order" in s1["response_text"].lower()

    # Tier 2 (0.60 - 0.85): asks confirmation ("Did I get that right?")
    med_store = _InMemoryVectorStore(
        fixed_neighbors=[
            {"intent": "read_cart", "language": "en", "text": "a", "similarity": 0.90},
            {"intent": "read_cart", "language": "hi", "text": "b", "similarity": 0.85},
            {"intent": "read_cart", "language": "mr", "text": "c", "similarity": 0.82},
            {"intent": "read_cart", "language": "hinglish", "text": "d", "similarity": 0.80},
            {"intent": "search", "language": "en", "text": "e", "similarity": 0.78},
        ]
    )  # 0.90 * 0.8 = 0.72
    med_router = SemanticRouter(store=med_store, embedder=_StubEmbedder())
    s2 = run_turn(default_state("en-IN"), "cart check please", db=None, router=med_router)  # type: ignore[arg-type]
    assert s2["pending_question"]["type"] == "confirm_intent"
    assert "Did I get that right?" in s2["response_text"]

    # Tier 3 (< 0.60): shows clarification chips, does not guess
    low_store = _InMemoryVectorStore(
        fixed_neighbors=[
            {"intent": "search", "language": "en", "text": "a", "similarity": 0.70},
            {"intent": "read_cart", "language": "en", "text": "b", "similarity": 0.65},
            {"intent": "cancel", "language": "en", "text": "c", "similarity": 0.60},
            {"intent": "undo", "language": "en", "text": "d", "similarity": 0.55},
            {"intent": "greeting", "language": "en", "text": "e", "similarity": 0.50},
        ]
    )  # 0.70 * 0.2 = 0.14
    low_router = SemanticRouter(store=low_store, embedder=_StubEmbedder())
    s3 = run_turn(default_state("en-IN"), "blah xyz", db=None, router=low_router)  # type: ignore[arg-type]
    assert s3["pending_question"] is None
    assert "did you want to" in s3["response_text"].lower()


def test_vector_store_fails_fast_without_neon_database_url():
    env = dict(os.environ)
    env["VECTOR_DATABASE_URL"] = ""
    env["NEON_DATABASE_URL"] = ""
    env["DATABASE_URL"] = ""
    proc = subprocess.run(
        [sys.executable, "-c", "import app.db.vector_store"],
        cwd=str(Path(__file__).resolve().parents[2]),
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
    assert "DATABASE_URL is required" in proc.stderr


def _has_vector_db_url() -> bool:
    if (
        os.environ.get("VECTOR_DATABASE_URL", "").strip()
        or os.environ.get("NEON_DATABASE_URL", "").strip()
        or os.environ.get("DATABASE_URL", "").strip()
    ):
        return True
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[3] / ".env")
    return bool(
        os.environ.get("VECTOR_DATABASE_URL", "").strip()
        or os.environ.get("NEON_DATABASE_URL", "").strip()
        or os.environ.get("DATABASE_URL", "").strip()
    )


@pytest.fixture(scope="module")
def router():
    if not _has_vector_db_url():
        pytest.skip("DATABASE_URL is not set; skipping live DB accuracy gates")

    from app.db.vector_store import NeonVectorStore, seed_exemplars

    store = NeonVectorStore()
    seed_exemplars(store=store)
    return SemanticRouter(store=store)


def test_single_query_latency(router):
    import time

    # Warm up model + pool connection
    router.route("weekly dabba subscribe karna hai")

    start = time.perf_counter()
    for _ in range(20):
        router.route("weekly dabba subscribe karna hai")
    elapsed = (time.perf_counter() - start) / 20
    assert elapsed < 0.5, f"route() took {elapsed:.3f}s, exceeds 500ms budget"


def test_nlu_accuracy_gate_against_neon(router):
    with open(EVAL_SET_PATH, "r", encoding="utf-8") as f:
        eval_items = json.load(f)

    totals: dict[str, int] = defaultdict(int)
    correct: dict[str, int] = defaultdict(int)
    for item in eval_items:
        pred = router.route(item["text"], k=5)["intent"]
        lang = item["language"]
        totals[lang] += 1
        totals["overall"] += 1
        if pred == item["intent"]:
            correct[lang] += 1
            correct["overall"] += 1

    lang_map = {"mr": "marathi", "hi": "hindi", "en": "english", "hinglish": "hinglish", "marathlish": "marathlish"}
    results = {"overall": correct["overall"] / max(1, totals["overall"])}
    for short, full in lang_map.items():
        results[full] = correct[short] / max(1, totals[short])

    assert results["overall"] > 0.85, f"Overall accuracy too low: {results}"
    assert results["marathi"] > 0.75, f"Marathi accuracy too low: {results}"
    assert results["hinglish"] > 0.80, f"Hinglish accuracy too low: {results}"


def test_dabba_accuracy_gate_against_neon(router):
    dabba_intents = {
        "subscribe_plan",
        "check_credits",
        "view_menu",
        "vote_menu",
        "set_drop_point",
        "join_squad",
    }
    with open(EVAL_SET_PATH, "r", encoding="utf-8") as f:
        eval_items = [e for e in json.load(f) if e["intent"] in dabba_intents]

    totals_all = 0
    correct_all = 0
    per_intent_tot: dict[str, int] = defaultdict(int)
    per_intent_ok: dict[str, int] = defaultdict(int)
    per_intent_lang_tot: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    per_intent_lang_ok: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for item in eval_items:
        pred = router.route(item["text"], k=5)["intent"]
        exp = item["intent"]
        lang = item["language"]
        totals_all += 1
        per_intent_tot[exp] += 1
        per_intent_lang_tot[exp][lang] += 1
        if pred == exp:
            correct_all += 1
            per_intent_ok[exp] += 1
            per_intent_lang_ok[exp][lang] += 1

    overall = correct_all / max(1, totals_all)
    per_intent = {k: per_intent_ok[k] / max(1, per_intent_tot[k]) for k in dabba_intents}
    per_intent_lang = {
        k: {lg: per_intent_lang_ok[k][lg] / max(1, per_intent_lang_tot[k][lg]) for lg in per_intent_lang_tot[k]}
        for k in dabba_intents
    }
    assert overall > 0.85, f"Overall Dabba accuracy too low: {overall:.3f}"
    for dabba_intent in dabba_intents:
        assert per_intent[dabba_intent] > 0.80, (
            f"{dabba_intent} below 0.80: {per_intent[dabba_intent]:.3f} "
            f"(per-language breakdown: {per_intent_lang[dabba_intent]})"
        )
