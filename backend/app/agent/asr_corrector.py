"""Catalog-grounded N-best + Phonetic ASR Error Correction (Phases 1 & 2).

Architecture:
  1. N-Best Rescoring: Evaluates Web Speech API / Whisper N-best hypotheses
     against the active catalog.
  2. ~O(1) Candidate Retriever: Phonetic-key bucket map + SymSpell-style delete
     index over phonetic keys + length-difference guard, keeping top K=200
     scored by:
       1.0 * exact_token_hits + 1.2 * fuzzy_similarity + 0.6 * phonetic_key_prefix_hit
  3. Global Span Alignment (Weighted Interval Scheduling DP): Enumerates all
     valid (span, entry, score) candidates and selects the non-overlapping set
     maximizing total score minus a small per-token edit cost.
  4. Layered Acceptance Gate + Closed-Vocabulary Rule: Loose 0.50 floor,
     length/phonetic-aware acceptance, filler-word stripping, and strict
     closed-vocabulary output (case-only edits discarded).
"""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
import json
import logging
import os
import re
import time
from typing import Any, Iterable, Optional, Union

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

from app.agent.catalog_providers import (
    DEFAULT_DABBA_PROVIDER,
    DEFAULT_LOCAL_DISH_PROVIDER,
    DEFAULT_SWIGGY_MCP_PROVIDER,
    CatalogProvider,
    ProviderItem,
)
from app.agent.phonetics import (
    normalize_for_phonetics,
    phonetic_encode,
    script_of,
)


_FUNCTION_WORDS = frozenset({
    "a", "an", "the", "is", "are", "am", "was", "were", "be", "to", "of",
    "in", "on", "at", "for", "from", "with", "by", "and", "or", "not", "no",
    "yes", "please", "want", "need", "order", "add", "remove", "get", "give",
    "show", "find", "search", "under", "below", "above", "rs", "rupees",
    "one", "two", "three", "four", "five", "hai", "hain", "ka", "ki", "ke",
    "ko", "se", "me", "mein", "pe", "par", "chahiye", "karo", "karna", "do",
    "de", "aur", "kya", "kitna", "which", "what", "how", "much", "many",
    "cancel", "confirm", "restaurant", "fastest", "best", "options", "my",
    "cart", "undo", "last", "item", "double", "quantity", "deliver", "home",
    "hostel", "check", "credits", "menu", "weeks", "week", "this", "today",
})

_FILLER_STOPWORDS = frozenset({"the", "a", "an", "is", "are", "of", "to", "ka", "ki", "ke"})

# Order-domain verb priors for N-best dialogue-context rescoring (Phase 4)
_ORDER_VERBS = frozenset({
    "add", "remove", "order", "confirm", "cancel", "deliver", "drop",
    "vote", "subscribe", "undo", "search", "show", "want", "need", "get",
    "give", "send", "select", "check", "join", "set",
})
_CART_OPEN_VERBS = frozenset({"add", "remove", "confirm", "cancel", "undo", "double"})
_CONFUSED_NON_ORDER_WORDS = frozenset({"had", "odd", "remote", "other", "border"})
_ORDER_BIGRAMS = frozenset({
    ("add", "to"), ("remove", "from"), ("drop", "at"), ("deliver", "to"),
    ("vote", "for"), ("confirm", "order"), ("cancel", "order"),
})


@dataclass(frozen=True)
class RetrievalConfig:
    top_k: int = 200
    w_exact_token: float = 1.0
    w_fuzzy: float = 1.2
    w_phonetic_prefix: float = 0.6
    per_token_cost: float = 0.02
    loose_floor: float = 0.50


def _sim(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    return SequenceMatcher(None, a, b).ratio()


def _fast_char_sim(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    # Quick upper-bound guard on length ratio before SequenceMatcher
    la, lb = len(a), len(b)
    if min(la, lb) / max(la, lb) < 0.45:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


@lru_cache(maxsize=4096)
def _symspell_deletes(key: str, max_dist: int = 1) -> tuple[str, ...]:
    """Generate 1-edit (and optionally 2-edit) deletes for SymSpell-style lookup."""
    deletes: set[str] = {key}
    if not key or max_dist <= 0:
        return tuple(deletes)
    layer = {key}
    for _ in range(max_dist):
        next_layer: set[str] = set()
        for item in layer:
            if len(item) <= 2:
                continue
            for idx in range(len(item)):
                d = item[:idx] + item[idx + 1 :]
                if d not in deletes:
                    deletes.add(d)
                    next_layer.add(d)
        layer = next_layer
    return tuple(deletes)


@dataclass(frozen=True)
class CatalogEntry:
    phrase: str          # Canonical lowercase dish phrase (e.g. "veg biryani")
    display: str         # Original dish name (e.g. "Veg Biryani")
    token_count: int
    tokens: tuple[str, ...]
    phonetic: str
    phonetic_collapsed: str
    phrase_collapsed: str = ""
    source: str = "dish"
    scope_id: str = ""
    popularity: float = 1.0


@dataclass(frozen=True)
class SpanCandidate:
    start: int
    end: int
    entry: CatalogEntry
    score: float
    dp_weight: float
    preserve_original: bool = False


def _fold_vowel_lengths(s: str) -> str:
    """Fold Indian-English / Hinglish long-short vowel variants (oo/u, ee/i, aa/a)."""
    return s.replace("oo", "u").replace("ee", "i").replace("aa", "a")


def _acoustic_similarity_precomputed(
    p_span: str,
    p_span_col: str,
    norm_span: str,
    norm_span_col: str,
    entry: CatalogEntry,
) -> tuple[float, float, float]:
    """Return (combined_score, phon_score, char_score) using precomputed span keys."""
    if not p_span or not entry.phonetic:
        return 0.0, 0.0, 0.0
    phon_score = max(
        _fast_char_sim(p_span, entry.phonetic),
        _fast_char_sim(p_span_col, entry.phonetic_collapsed),
    )
    f_span = _fold_vowel_lengths(norm_span)
    f_span_col = _fold_vowel_lengths(norm_span_col)
    f_phrase = _fold_vowel_lengths(entry.phrase)
    f_phrase_col = _fold_vowel_lengths(entry.phrase_collapsed)
    char_score = max(
        _fast_char_sim(f_span, f_phrase),
        _fast_char_sim(f_span_col, f_phrase_col),
    )
    return 0.62 * phon_score + 0.38 * char_score, phon_score, char_score


class CatalogPhoneticIndex:
    """In-memory SymSpell + phonetic-bucket index with DP span alignment."""

    def __init__(
        self,
        dish_names: Iterable[Union[str, ProviderItem]],
        config: Optional[RetrievalConfig] = None,
    ) -> None:
        self.config = config or RetrievalConfig()
        seen: set[str] = set()
        entries: list[CatalogEntry] = []
        tokens: set[str] = set()

        # Inverted lookup structures for ~O(1) candidate retrieval
        self._phon_buckets: dict[str, set[int]] = {}
        self._prefix_buckets: dict[str, set[int]] = {}
        self._token_buckets: dict[str, set[int]] = {}
        self._delete_buckets: dict[str, set[int]] = {}

        for raw in dish_names:
            if isinstance(raw, ProviderItem):
                raw_surface = raw.surface
                source = raw.source
                scope_id = raw.scope_id
                popularity = raw.popularity
            else:
                raw_surface = raw
                source = "dish"
                scope_id = ""
                popularity = 1.0

            cleaned = re.sub(r"\s+", " ", (raw_surface or "").strip())
            if not cleaned:
                continue
            low = cleaned.lower()
            if low in seen:
                continue
            seen.add(low)
            toks = tuple(low.split())
            phon = phonetic_encode(low)
            phon_col = phon.replace(" ", "")
            idx = len(entries)
            entry = CatalogEntry(
                phrase=low,
                display=cleaned,
                token_count=len(toks),
                tokens=toks,
                phonetic=phon,
                phonetic_collapsed=phon_col,
                phrase_collapsed=low.replace(" ", ""),
                source=source,
                scope_id=scope_id,
                popularity=popularity,
            )
            entries.append(entry)

            for t in toks:
                if len(t) >= 3:
                    tokens.add(t)
                self._token_buckets.setdefault(t, set()).add(idx)
                pt = phonetic_encode(t)
                if pt:
                    self._phon_buckets.setdefault(pt, set()).add(idx)
                    if len(pt) >= 3:
                        self._prefix_buckets.setdefault(pt[:3], set()).add(idx)
                    for d in _symspell_deletes(pt, max_dist=1):
                        self._delete_buckets.setdefault(d, set()).add(idx)

            if phon_col:
                self._phon_buckets.setdefault(phon_col, set()).add(idx)
                if len(phon_col) >= 3:
                    self._prefix_buckets.setdefault(phon_col[:3], set()).add(idx)
                for d in _symspell_deletes(phon_col, max_dist=1):
                    self._delete_buckets.setdefault(d, set()).add(idx)

        self.entries: tuple[CatalogEntry, ...] = tuple(entries)
        self._phrase_to_entry: dict[str, CatalogEntry] = {e.phrase: e for e in entries}
        self.exact_phrases: frozenset[str] = frozenset(seen)
        self.catalog_tokens: frozenset[str] = frozenset(tokens)

    def retrieve_candidates(
        self,
        query_span: str,
        active_scope_id: Optional[str] = None,
        _pre_normalized: bool = False,
    ) -> list[CatalogEntry]:
        """~O(1) candidate retrieval via phonetic buckets + SymSpell deletes, ranked to top K."""
        if not self.entries:
            return []
        if _pre_normalized:
            norm = query_span
        else:
            norm = re.sub(r"[^a-z0-9\s]", " ", normalize_for_phonetics(query_span))
            norm = re.sub(r"\s+", " ", norm).strip()
        if not norm:
            return []

        q_tokens = norm.split()
        q_phon = phonetic_encode(norm)
        q_phon_col = q_phon.replace(" ", "")

        cand_ids: set[int] = set()
        for t in q_tokens:
            cand_ids.update(self._token_buckets.get(t, ()))
            pt = phonetic_encode(t)
            if pt:
                cand_ids.update(self._phon_buckets.get(pt, ()))
                if len(cand_ids) < 250:
                    if len(pt) >= 3:
                        pb = self._prefix_buckets.get(pt[:3], ())
                        if len(pb) <= 250:
                            cand_ids.update(pb)
                    for d in _symspell_deletes(pt, max_dist=1):
                        db_set = self._delete_buckets.get(d, ())
                        if len(db_set) <= 250:
                            cand_ids.update(db_set)
                        if len(cand_ids) >= 250:
                            break

        if q_phon_col:
            cand_ids.update(self._phon_buckets.get(q_phon_col, ()))
            if len(cand_ids) < 250:
                if len(q_phon_col) >= 3:
                    pb2 = self._prefix_buckets.get(q_phon_col[:3], ())
                    if len(pb2) <= 250:
                        cand_ids.update(pb2)
                for d in _symspell_deletes(q_phon_col, max_dist=1):
                    db_set2 = self._delete_buckets.get(d, ())
                    if len(db_set2) <= 250:
                        cand_ids.update(db_set2)
                    if len(cand_ids) >= 250:
                        break

        if not cand_ids:
            return []

        cfg = self.config
        q_len = len(norm)
        q_tok_set = set(q_tokens)
        scored: list[tuple[float, CatalogEntry]] = []

        from itertools import islice
        for eid in islice(cand_ids, 80):
            entry = self.entries[eid]
            # Length-difference speed guard
            e_len = len(entry.phrase)
            if abs(q_len - e_len) > max(5, int(0.5 * max(q_len, e_len))):
                continue

            exact_hits = len(q_tok_set & set(entry.tokens))
            fuzzy = _fast_char_sim(q_phon_col, entry.phonetic_collapsed)
            prefix_hit = 1.0 if (q_phon_col[:2] and entry.phonetic_collapsed.startswith(q_phon_col[:2])) else 0.0
            r_score = (
                cfg.w_exact_token * exact_hits
                + cfg.w_fuzzy * fuzzy
                + cfg.w_phonetic_prefix * prefix_hit
                + (0.15 if active_scope_id and entry.scope_id == active_scope_id else 0.0)
            )
            scored.append((r_score, entry))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [entry for _, entry in scored[: cfg.top_k]]

    def _passes_layered_gate(
        self,
        low_span: str,
        entry: CatalogEntry,
        sim: float,
        phon_sim: float,
    ) -> bool:
        """Layered acceptance gate: loose 0.50 floor + length/phonetic strictness."""
        if sim < self.config.loose_floor:
            return False

        # Short names need higher similarity to prevent false positives
        if entry.token_count == 1 or len(entry.phrase) <= 6:
            return sim >= 0.84

        # Multi-word entries: relax slightly when phonetic skeleton strongly agrees
        if phon_sim >= 0.80:
            return sim >= 0.74
        return sim >= 0.81

    def score_hypothesis(
        self,
        hypothesis: str,
        top1_phonetic: str,
        confidence: Optional[float] = None,
        dialogue_state: Optional[dict[str, Any]] = None,
    ) -> float:
        """Feature-based N-best hypothesis score (never first-wins)."""
        low = re.sub(r"[^a-z0-9\s]", " ", normalize_for_phonetics(hypothesis))
        low = re.sub(r"\s+", " ", low).strip()
        if not low:
            return -10.0

        toks = low.split()
        entity_score = self.hypothesis_catalog_score(hypothesis)

        # Phonetic faithfulness to top-1 acoustic transcript
        hyp_phon = phonetic_encode(low).replace(" ", "")
        phon_faith = _fast_char_sim(hyp_phon, top1_phonetic) if top1_phonetic else 1.0

        # Dialogue prior: verb-lexicon + order-domain bigrams + cart state
        dlg = dialogue_state or {}
        cart_open = bool(dlg.get("cart_open"))
        pending_conf = bool(dlg.get("pending_confirmation"))
        verb_prior = 0.0
        for idx_t, t in enumerate(toks):
            if t in _ORDER_VERBS:
                verb_prior += 0.85
                if cart_open and t in _CART_OPEN_VERBS:
                    verb_prior += 0.65
                if pending_conf and t in ("confirm", "cancel", "yes", "no"):
                    verb_prior += 0.80
                # Verb followed by a catalog token or dish phrase is a strong bigram
                if idx_t + 1 < len(toks) and toks[idx_t + 1] in self.catalog_tokens:
                    verb_prior += 0.45
            elif t in _CONFUSED_NON_ORDER_WORDS:
                verb_prior -= 0.70

            if idx_t + 1 < len(toks) and (t, toks[idx_t + 1]) in _ORDER_BIGRAMS:
                verb_prior += 0.35

        conf_feat = float(confidence) * 0.40 if confidence is not None else 0.0
        len_tie = min(len(toks), 12) * 0.01

        return entity_score + 1.10 * phon_faith + verb_prior + conf_feat + len_tie

    def _constrained_llm_select(
        self,
        hyps: list[str],
        candidates: list[CatalogEntry],
        timeout_s: float = 0.8,
    ) -> Optional[str]:
        """Optional constrained LLM-Select behind USE_LLM_ASR_SELECT=1 (Gemini or Groq)."""
        if os.getenv("USE_LLM_ASR_SELECT", "0") != "1":
            return None
        gemini_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
        groq_key = os.getenv("GROQ_API_KEY", "").strip()
        if not gemini_key and not groq_key:
            return None

        t0 = time.perf_counter()
        try:
            cand_phrases = [e.phrase for e in candidates[:25]]
            prompt = (
                "Pick the best ASR hypothesis index (0-based) for food ordering, "
                "and optionally map one noisy span to an EXACT phrase from catalog_candidates.\n"
                f"hypotheses: {json.dumps(hyps)}\n"
                f"catalog_candidates: {json.dumps(cand_phrases)}\n"
                'Return JSON only: {"index": 0, "replace_from": null, "replace_to": null}'
            )
            raw_json = "{}"
            total_tokens = None

            if gemini_key:
                from google import genai
                from google.genai import types

                client = genai.Client(api_key=gemini_key)
                resp = client.models.generate_content(
                    model=os.getenv("GEMINI_ASR_MODEL", "gemini-3.5-flash-lite"),
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.0,
                        max_output_tokens=80,
                        response_mime_type="application/json",
                    ),
                )
                raw_json = resp.text or "{}"
                usage = getattr(resp, "usage_metadata", None)
                total_tokens = getattr(usage, "total_token_count", None)
            else:
                from groq import Groq

                client = Groq(api_key=groq_key, timeout=timeout_s)
                resp = client.chat.completions.create(
                    model="llama-3.1-8b-instant",
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.0,
                    max_tokens=80,
                    response_format={"type": "json_object"},
                )
                raw_json = resp.choices[0].message.content or "{}"
                usage = getattr(resp, "usage", None)
                total_tokens = getattr(usage, "total_tokens", None)

            latency_ms = (time.perf_counter() - t0) * 1000.0
            logger.info("llm_asr_select latency_ms=%.1f tokens=%s", latency_ms, total_tokens)
            data = json.loads(raw_json)
            idx = int(data.get("index", 0))
            chosen = hyps[idx] if 0 <= idx < len(hyps) else hyps[0]

            rep_from = data.get("replace_from")
            rep_to = data.get("replace_to")
            # Deterministically verify every proposal (closed-vocabulary + similarity floor)
            if (
                isinstance(rep_from, str)
                and isinstance(rep_to, str)
                and rep_to.lower() in self.exact_phrases
                and rep_from.lower() != rep_to.lower()
                and rep_from.lower() in chosen.lower()
                and _fast_char_sim(rep_from.lower(), rep_to.lower()) >= 0.50
            ):
                chosen = re.sub(re.escape(rep_from), rep_to.lower(), chosen, count=1, flags=re.IGNORECASE)
            return chosen
        except Exception as exc:
            logger.debug("llm_asr_select fallback: %s", exc)
            return None
    def hypothesis_catalog_score(self, hypothesis: str) -> float:
        """Score an ASR hypothesis by how cleanly it grounds to catalog dishes (O(W^2))."""
        low = re.sub(r"[^a-z0-9\s]", " ", normalize_for_phonetics(hypothesis))
        low = re.sub(r"\s+", " ", low).strip()
        if not low:
            return 0.0
        toks = low.split()
        n = len(toks)
        score = 0.0
        for i in range(n):
            for k in (1, 2, 3, 4):
                if i + k <= n:
                    sub = " ".join(toks[i : i + k])
                    if sub in self.exact_phrases:
                        score += 2.0 * k
        for tok in toks:
            if tok in self.catalog_tokens and tok not in _FUNCTION_WORDS:
                score += 0.5
        return score

    @staticmethod
    def select_non_overlapping_dp(candidates: list[SpanCandidate]) -> list[SpanCandidate]:
        """Weighted interval scheduling DP to pick best non-overlapping span edits."""
        if not candidates:
            return []
        # Sort by end index ascending
        sorted_cands = sorted(candidates, key=lambda c: (c.end, c.start))
        m = len(sorted_cands)
        ends = [c.end for c in sorted_cands]

        # p[j] = rightmost candidate index i < j with ends[i] <= sorted_cands[j].start
        p = [-1] * m
        for j in range(m):
            start_j = sorted_cands[j].start
            lo, hi = 0, j - 1
            best = -1
            while lo <= hi:
                mid = (lo + hi) // 2
                if ends[mid] <= start_j:
                    best = mid
                    lo = mid + 1
                else:
                    hi = mid - 1
            p[j] = best

        dp = [0.0] * (m + 1)
        take = [False] * m
        for j in range(m):
            incl = sorted_cands[j].dp_weight + (dp[p[j] + 1] if p[j] >= 0 else 0.0)
            excl = dp[j]
            if incl > excl:
                dp[j + 1] = incl
                take[j] = True
            else:
                dp[j + 1] = excl

        chosen: list[SpanCandidate] = []
        j = m - 1
        while j >= 0:
            if take[j]:
                chosen.append(sorted_cands[j])
                j = p[j]
            else:
                j -= 1
        chosen.reverse()
        return chosen

    def correct_text_with_details(self, text: str) -> tuple[str, list[dict]]:
        """Ground noisy ASR spans in `text` and return (corrected, edits)."""
        raw = (text or "").strip()
        if not raw or not self.entries:
            return raw, []

        words = raw.split()
        n = len(words)
        # Precompute per-word normalized tokens once instead of running regexes per window
        word_norms: list[str] = []
        word_non_latin: list[bool] = []
        for w in words:
            w_core = w.rstrip(",?.!।")
            word_non_latin.append(script_of(w_core) != "latin")
            wn = re.sub(r"[^a-z0-9\s]", " ", normalize_for_phonetics(w_core))
            word_norms.append(re.sub(r"\s+", " ", wn).strip())

        candidates: list[SpanCandidate] = []

        for i in range(n):
            for span_len in (1, 2, 3, 4):
                if i + span_len > n:
                    continue
                low_span = " ".join(x for x in word_norms[i : i + span_len] if x)
                if not low_span or low_span.isdigit():
                    continue
                is_non_latin = any(word_non_latin[i : i + span_len])
                core_span = " ".join(words[i : i + span_len]).rstrip(",?.!।")

                if low_span in self.exact_phrases:
                    entry = self._phrase_to_entry.get(low_span)
                    if entry is not None:
                        candidates.append(
                            SpanCandidate(
                                start=i,
                                end=i + span_len,
                                entry=entry,
                                score=1.0,
                                dp_weight=1.0 * span_len,
                                preserve_original=not is_non_latin,
                            )
                        )
                    continue

                span_tokens = low_span.split()
                if span_len == 1 and (low_span in _FUNCTION_WORDS or len(low_span) < 5):
                    continue
                if span_len >= 2:
                    has_anchor = any(t in self.catalog_tokens for t in span_tokens)
                    non_func = sum(1 for t in span_tokens if t not in _FUNCTION_WORDS)
                    if not has_anchor and non_func < span_len:
                        continue
                    if all(t in _FUNCTION_WORDS for t in span_tokens):
                        continue

                # Filler-word tolerance: strip ONLY internal/trailing stopwords (never leading!)
                variants = [low_span]
                if len(span_tokens) >= 2 and span_tokens[0] not in _FILLER_STOPWORDS:
                    stripped = " ".join(
                        [span_tokens[0]] + [t for t in span_tokens[1:] if t not in _FILLER_STOPWORDS]
                    )
                    if stripped != low_span and len(stripped.split()) >= 1:
                        variants.append(stripped)

                retrieved = self.retrieve_candidates(low_span, _pre_normalized=True)
                if not retrieved and len(variants) > 1:
                    retrieved = self.retrieve_candidates(variants[1], _pre_normalized=True)

                best_entry: Optional[CatalogEntry] = None
                best_sim = 0.0
                best_phon = 0.0
                best_v_tok_count = len(span_tokens)
                used_filler_strip = False
                for v_idx, v in enumerate(variants):
                    v_tok_count = len(v.split())
                    p_v = phonetic_encode(v)
                    p_v_col = p_v.replace(" ", "")
                    v_col = v.replace(" ", "")
                    for entry in retrieved[:15]:
                        # Prevent 1-token span from expanding into a 2+ token dish (e.g. "masala" -> "masala chai")
                        if v_tok_count == 1 and entry.token_count >= 2:
                            continue
                        if abs(entry.token_count - v_tok_count) > 1:
                            continue
                        # Stronger match guard for Devanagari spans
                        if is_non_latin and entry.token_count != v_tok_count:
                            continue
                        sim, phon_sim, _ = _acoustic_similarity_precomputed(
                            p_v, p_v_col, v, v_col, entry
                        )
                        if sim > best_sim:
                            best_sim = sim
                            best_phon = phon_sim
                            best_entry = entry
                            best_v_tok_count = v_tok_count
                            used_filler_strip = v_idx > 0

                if best_entry is not None and self._passes_layered_gate(
                    low_span, best_entry, best_sim, best_phon
                ):
                    if is_non_latin and best_sim < 0.85:
                        continue
                    if core_span.lower() == best_entry.phrase:
                        continue
                    filler_bonus = 0.03 if used_filler_strip else 0.0
                    mismatch_penalty = 0.08 * abs(best_entry.token_count - best_v_tok_count)
                    dp_w = (
                        best_sim
                        + filler_bonus
                        - mismatch_penalty
                        - self.config.per_token_cost * max(0, span_len - 1)
                    )
                    candidates.append(
                        SpanCandidate(
                            start=i,
                            end=i + span_len,
                            entry=best_entry,
                            score=best_sim,
                            dp_weight=dp_w,
                            preserve_original=False,
                        )
                    )

        chosen = self.select_non_overlapping_dp(candidates)
        if not chosen:
            return raw, []

        out: list[str] = []
        edits: list[dict] = []
        cursor = 0
        for c in chosen:
            while cursor < c.start:
                out.append(words[cursor])
                cursor += 1
            if c.preserve_original:
                out.extend(words[c.start : c.end])
            else:
                raw_span = " ".join(words[c.start : c.end])
                m_punct = re.match(r"^(.*?)([,?.!।]*)$", raw_span)
                core_span = (m_punct.group(1) if m_punct else raw_span).strip()
                punct = m_punct.group(2) if m_punct else ""
                out.append(f"{c.entry.phrase}{punct}")
                if core_span.lower() != c.entry.phrase:
                    edits.append({
                        "from": core_span,
                        "to": c.entry.phrase,
                        "source": c.entry.source,
                        "score": round(float(c.score), 3),
                    })
            cursor = c.end
        while cursor < n:
            out.append(words[cursor])
            cursor += 1

        return " ".join(out), edits

    def correct_text(self, text: str) -> str:
        """Ground noisy ASR spans in `text` via retriever + DP global alignment."""
        corrected, _ = self.correct_text_with_details(text)
        return corrected

    def resolve_with_details(
        self,
        transcript: str,
        alternatives: Optional[list[str]] = None,
        alt_confidences: Optional[list[float]] = None,
        dialogue_state: Optional[dict[str, Any]] = None,
    ) -> tuple[str, list[dict]]:
        """Two-stage ASR correction returning (corrected_text, edits)."""
        primary = (transcript or "").strip()
        if not primary:
            return primary, []

        hyps = [primary]
        confs: list[Optional[float]] = [
            alt_confidences[0] if alt_confidences and len(alt_confidences) > 0 else None
        ]
        if alternatives:
            for idx_a, alt in enumerate(alternatives):
                a = (alt or "").strip()
                if a and a not in hyps:
                    hyps.append(a)
                    c = (
                        alt_confidences[idx_a]
                        if alt_confidences and idx_a < len(alt_confidences)
                        else None
                    )
                    confs.append(c)

        nbest_edit: Optional[dict] = None
        if len(hyps) == 1:
            chosen = primary
        else:
            top1_phon = phonetic_encode(primary).replace(" ", "")
            scored = [
                (
                    self.score_hypothesis(h, top1_phon, confs[i], dialogue_state),
                    h,
                )
                for i, h in enumerate(hyps)
            ]
            scored.sort(key=lambda x: x[0], reverse=True)
            chosen = scored[0][1]

            top_conf = confs[0]
            margin_close = len(scored) >= 2 and abs(scored[0][0] - scored[1][0]) < 0.35
            low_conf = top_conf is not None and top_conf < 0.65
            if margin_close or low_conf:
                llm_choice = self._constrained_llm_select(
                    hyps, self.retrieve_candidates(chosen)
                )
                if llm_choice:
                    chosen = llm_choice

            if chosen.lower() != primary.lower():
                nbest_edit = {
                    "from": primary,
                    "to": chosen,
                    "source": "nbest_rescore",
                    "score": round(float(scored[0][0]), 3),
                }

        corrected, span_edits = self.correct_text_with_details(chosen)
        edits = ([nbest_edit] if nbest_edit else []) + span_edits
        return corrected, edits

    def resolve(
        self,
        transcript: str,
        alternatives: Optional[list[str]] = None,
        alt_confidences: Optional[list[float]] = None,
        dialogue_state: Optional[dict[str, Any]] = None,
    ) -> str:
        """Two-stage ASR correction: feature-scored N-best selection then DP phonetic grounding."""
        corrected, _ = self.resolve_with_details(
            transcript,
            alternatives=alternatives,
            alt_confidences=alt_confidences,
            dialogue_state=dialogue_state,
        )
        return corrected


_INDEX_CACHE: dict[tuple[tuple[str, str], ...], CatalogPhoneticIndex] = {}


def select_providers(context: Optional[dict[str, Any]] = None) -> list[CatalogProvider]:
    """Select active catalog providers based on conversation mode and context."""
    ctx = context or {}
    mode = ctx.get("mode", "food_order")
    if mode == "dabba":
        return [DEFAULT_DABBA_PROVIDER, DEFAULT_LOCAL_DISH_PROVIDER]
    providers: list[CatalogProvider] = [DEFAULT_LOCAL_DISH_PROVIDER]
    if ctx.get("live_menu_items") or ctx.get("active_restaurant_id"):
        providers.append(DEFAULT_SWIGGY_MCP_PROVIDER)
    return providers


def get_catalog_index(
    db: Optional[Session],
    providers: Optional[list[CatalogProvider]] = None,
    context: Optional[dict[str, Any]] = None,
) -> Optional[CatalogPhoneticIndex]:
    """Load and cache the phonetic index ONCE per (provider, version) in memory."""
    active_providers = providers or select_providers(context)
    version_key = tuple((p.name, p.get_version(db, context)) for p in active_providers)
    cached = _INDEX_CACHE.get(version_key)
    if cached is not None:
        return cached

    items: list[ProviderItem] = []
    for p in active_providers:
        items.extend(p.fetch_items(db, context))
    if not items:
        return None

    idx = CatalogPhoneticIndex(items)
    if len(_INDEX_CACHE) >= 16:
        _INDEX_CACHE.clear()
    _INDEX_CACHE[version_key] = idx
    return idx


def warm_catalog_caches(db: Optional[Session]) -> None:
    """Warm default catalog indexes at startup."""
    get_catalog_index(db, context={"mode": "food_order"})
    get_catalog_index(db, context={"mode": "dabba"})


def correct_asr_utterance_with_details(
    transcript: str,
    db: Optional[Session] = None,
    alternatives: Optional[list[str]] = None,
    context: Optional[dict[str, Any]] = None,
    providers: Optional[list[CatalogProvider]] = None,
    alt_confidences: Optional[list[float]] = None,
) -> tuple[str, list[dict]]:
    """Correct an ASR utterance and return (corrected_text, edits)."""
    idx = get_catalog_index(db, providers=providers, context=context)
    if idx is None:
        return transcript, []
    return idx.resolve_with_details(
        transcript,
        alternatives=alternatives,
        alt_confidences=alt_confidences,
        dialogue_state=(context or {}).get("dialogue_state"),
    )


def correct_asr_utterance(
    transcript: str,
    db: Optional[Session] = None,
    alternatives: Optional[list[str]] = None,
    context: Optional[dict[str, Any]] = None,
    providers: Optional[list[CatalogProvider]] = None,
    alt_confidences: Optional[list[float]] = None,
) -> str:
    """Correct an ASR utterance using N-best rescoring + catalog phonetic grounding."""
    corrected, _ = correct_asr_utterance_with_details(
        transcript,
        db=db,
        alternatives=alternatives,
        context=context,
        providers=providers,
        alt_confidences=alt_confidences,
    )
    return corrected
