"""Unit tests for Catalog-Grounded N-Best + Phonetic ASR Error Correction."""

from __future__ import annotations

from app.agent.asr_corrector import CatalogPhoneticIndex


SAMPLE_CATALOG = [
    "Veg Biryani",
    "Chicken Biryani",
    "Paneer Tikka",
    "Masala Dosa",
    "Veg Burger",
    "Hakka Noodles",
    "Butter Chicken",
    "Dal Makhani",
]


def test_phonetic_grounding_fixes_homophones_from_catalog():
    idx = CatalogPhoneticIndex(SAMPLE_CATALOG)

    assert idx.resolve("Which Biryani") == "veg biryani"
    assert idx.resolve("wedge biryani under 200") == "veg biryani under 200"
    assert idx.resolve("witch burger please") == "veg burger please"
    assert idx.resolve("masala those") == "masala dosa"
    assert idx.resolve("panini tikka") == "paneer tikka"


def test_phonetic_grounding_does_not_rewrite_conversational_phrases():
    idx = CatalogPhoneticIndex(SAMPLE_CATALOG)

    assert idx.resolve("which one is best") == "which one is best"
    assert idx.resolve("show me options under 200") == "show me options under 200"
    assert idx.resolve("confirm order please") == "confirm order please"


def test_nbest_rescoring_promotes_catalog_hypothesis():
    idx = CatalogPhoneticIndex(SAMPLE_CATALOG)

    corrected = idx.resolve(
        "order pitch biryani",
        alternatives=["order pitch biryani", "order veg biryani", "order rich biryani"],
    )
    assert corrected == "order veg biryani"


def test_devanagari_and_mixed_script_phonetics():
    from app.agent.phonetics import phonetic_encode, script_of

    assert script_of("व्हेज बिर्याणी") == "devanagari"
    assert script_of("व्हेज बिर्याणी under 200") == "mixed"
    assert phonetic_encode("व्हेज बिर्याणी") != ""

    idx = CatalogPhoneticIndex(SAMPLE_CATALOG)
    assert idx.resolve("व्हेज बिर्याणी") == "veg biryani"
    assert idx.resolve("व्हेज बिर्याणी under 200") == "veg biryani under 200"
    assert idx.resolve("मसाला डोसा") == "masala dosa"


def test_dp_span_selection_prefers_higher_scoring_overlap():
    from app.agent.asr_corrector import CatalogEntry, SpanCandidate

    e1 = CatalogEntry(
        phrase="foo bar", display="Foo Bar", token_count=2,
        tokens=("foo", "bar"), phonetic="f br", phonetic_collapsed="fbr",
    )
    e2 = CatalogEntry(
        phrase="bar baz", display="Bar Baz", token_count=2,
        tokens=("bar", "baz"), phonetic="br bs", phonetic_collapsed="brbs",
    )
    cands = [
        SpanCandidate(start=0, end=2, entry=e1, score=0.79, dp_weight=0.77),
        SpanCandidate(start=1, end=3, entry=e2, score=0.95, dp_weight=0.93),
    ]
    chosen = CatalogPhoneticIndex.select_non_overlapping_dp(cands)
    assert len(chosen) == 1
    assert chosen[0].entry.phrase == "bar baz"


def test_filler_split_masala_those_are():
    idx = CatalogPhoneticIndex(SAMPLE_CATALOG)
    assert idx.resolve("masala those are") == "masala dosa"


def test_latency_under_15ms_p95_for_5000_entry_catalog():
    import gc
    import time

    big_catalog = list(SAMPLE_CATALOG) + [f"Special Dish {i} Curry" for i in range(5000)]
    idx = CatalogPhoneticIndex(big_catalog)
    queries = [
        "which biryani under 200",
        "masala those are",
        "panini tikka please",
        "show me options under 200",
        "व्हेज बिर्याणी under 200",
    ]
    # Warm up caches and settle GC from 5,000-entry index construction
    for q in queries:
        idx.resolve(q)
    gc.collect()

    latencies = []
    for _ in range(10):
        for q in queries:
            t0 = time.perf_counter()
            idx.resolve(q)
            latencies.append((time.perf_counter() - t0) * 1000.0)
    latencies.sort()
    p95 = latencies[int(0.95 * len(latencies))]
    assert p95 < 15.0, f"p95 latency {p95:.2f}ms exceeded 15ms budget"


def test_catalog_provider_cache_reuse_zero_extra_db_queries():
    from app.agent.asr_corrector import _INDEX_CACHE, correct_asr_utterance
    from app.agent.catalog_providers import CatalogProvider, ProviderItem

    class _CountingProvider(CatalogProvider):
        name = "counting_test"

        def __init__(self) -> None:
            self.fetch_calls = 0

        def get_version(self, db, context=None) -> str:
            return "v_fixed_1"

        def fetch_items(self, db, context=None) -> list[ProviderItem]:
            self.fetch_calls += 1
            return [
                ProviderItem(surface="Veg Biryani", source="dish"),
                ProviderItem(surface="Hostel Gate 2", source="drop_point"),
            ]

    _INDEX_CACHE.clear()
    provider = _CountingProvider()
    assert correct_asr_utterance("which biryani", providers=[provider]) == "veg biryani"
    assert correct_asr_utterance("hostel get 2", providers=[provider]) == "hostel gate 2"
    assert correct_asr_utterance("which biryani", providers=[provider]) == "veg biryani"
    # fetch_items must only be called ONCE for the same version across multiple turns
    assert provider.fetch_calls == 1


def test_nbest_dialogue_prior_resolves_add_vs_had_tie():
    idx = CatalogPhoneticIndex(SAMPLE_CATALOG)

    # Even if "had veg biryani" is first in alternatives, dialogue prior picks "add veg biryani"
    res = idx.resolve(
        "had veg biryani",
        alternatives=["had veg biryani", "add veg biryani"],
        dialogue_state={"cart_open": True},
    )
    assert res == "add veg biryani"

    # Also works regardless of list order
    res_rev = idx.resolve(
        "add veg biryani",
        alternatives=["add veg biryani", "had veg biryani"],
        dialogue_state={"cart_open": True},
    )
    assert res_rev == "add veg biryani"


def test_whisper_bias_prompt_respects_224_token_cap_and_relevance_order():
    from app.agent.asr_provider import WHISPER_PROMPT_MAX_TOKENS, _estimate_tokens, build_whisper_bias_prompt

    many_dishes = [f"Special Dish {i}" for i in range(120)]
    prompt = build_whisper_bias_prompt(
        catalog_names=many_dishes,
        active_restaurant="Biryani Express",
        cart_items=["Veg Biryani"],
    )
    assert _estimate_tokens(prompt) <= WHISPER_PROMPT_MAX_TOKENS
    # Spoken-style sentence, most relevant items placed LAST
    assert prompt.startswith("I want to order food such as ")
    assert prompt.endswith("Veg Biryani and Biryani Express.")


def test_resolve_with_details_returns_edit_metadata_for_ui_bubble():
    idx = CatalogPhoneticIndex(SAMPLE_CATALOG)
    corrected, edits = idx.resolve_with_details("which biryani under 200")
    assert corrected == "veg biryani under 200"
    assert len(edits) == 1
    assert edits[0]["from"].lower() == "which biryani"
    assert edits[0]["to"] == "veg biryani"
    assert edits[0]["source"] == "dish"
    assert edits[0]["score"] >= 0.74


def test_devanagari_passthrough_leaves_unmatched_spans_unchanged():
    idx = CatalogPhoneticIndex(SAMPLE_CATALOG)

    # Unmatched Devanagari sentences must pass through untouched
    assert idx.resolve("मला दोन प्लेट हवे आहेत") == "मला दोन प्लेट हवे आहेत"
    assert idx.resolve("आज खूप छान दिवस आहे") == "आज खूप छान दिवस आहे"
    assert idx.resolve("कृपया ऑर्डर कन्फर्म करा") == "कृपया ऑर्डर कन्फर्म करा"

    # Only matched catalog span is rewritten; surrounding Devanagari is preserved
    assert idx.resolve("मला व्हेज बिर्याणी हवी आहे") == "मला veg biryani हवी आहे"


def test_dev_failure_regressions_fixed():
    idx = CatalogPhoneticIndex(
        SAMPLE_CATALOG + ["Paneer Butter Masala", "Aloo Gobhi", "Masala Chai", "Butter Naan"]
    )

    # 1. No 1-token prefix collision ("masala" -> "masala chai", "butter" -> "butter naan")
    assert idx.resolve("search panir butter masala") == "search paneer butter masala"
    # 2. No leading-stopword swallowing ("is alu gobi" keeps "is")
    assert idx.resolve("is alu gobi in todays menu") == "is aloo gobhi in todays menu"
    # 3. Devanagari multi-word span grounds cleanly to the exact 3-word dish (not fragmented)
    assert idx.resolve("पनीर बटर मसाला दाखवा") == "paneer butter masala दाखवा"
