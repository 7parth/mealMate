"""Catalog-grounded N-best + Phonetic ASR Error Correction.

Implements the two-stage ASR post-processing architecture for voice ordering:
  1. N-Best Rescoring: Evaluates Web Speech API / Whisper N-best hypotheses
     against the active restaurant Dish catalog and promotes hypotheses with
     higher catalog phrase coverage.
  2. Phonetic Catalog Grounding: Encodes catalog dish names using an
     Indian-English acoustic-phonetic representation (handling w/v merger,
     aspirated stops, sibilant/affricate confusions, and vowel reduction) and
     matches sliding 1-to-3-word spans from the transcript against the live
     catalog index using combined phonetic + orthographic similarity.

Zero hardcoded dish or homophone word lists are used; all corrections are
dynamically grounded in the database Dish catalog.
"""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
import re
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from app.agent.phonetics import (
    CROSS_SCRIPT_ALIASES,
    normalize_for_phonetics,
    phonetic_encode,
    script_of,
)


# Common English/Hinglish/Marathlish function words that should never be
# rewritten as a standalone 1-word dish match.
_FUNCTION_WORDS = frozenset({
    "a", "an", "the", "is", "are", "am", "was", "were", "be", "to", "of",
    "in", "on", "at", "for", "from", "with", "by", "and", "or", "not", "no",
    "yes", "please", "want", "need", "order", "add", "remove", "get", "give",
    "show", "find", "search", "under", "below", "above", "rs", "rupees",
    "one", "two", "three", "four", "five", "hai", "hain", "ka", "ki", "ke",
    "ko", "se", "me", "mein", "pe", "par", "chahiye", "karo", "karna", "do",
    "de", "aur", "kya", "kitna", "which", "what", "how", "much", "many",
})


def _sim(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    return SequenceMatcher(None, a, b).ratio()


def _acoustic_similarity(span: str, candidate: str) -> float:
    """Weighted phonetic + orthographic similarity between two phrases."""
    p_span = phonetic_encode(span)
    p_cand = phonetic_encode(candidate)
    if not p_span or not p_cand:
        return 0.0
    # Compare both token-aligned and space-collapsed phonetic skeletons to handle
    # ASR word-boundary splits/merges (e.g., "butter chicken" <-> "but her chicken").
    phon_score = max(
        _sim(p_span, p_cand),
        _sim(p_span.replace(" ", ""), p_cand.replace(" ", "")),
    )
    norm_span = re.sub(r"[^a-z0-9\s]", " ", normalize_for_phonetics(span))
    norm_span = re.sub(r"\s+", " ", norm_span).strip()
    norm_cand = re.sub(r"[^a-z0-9\s]", " ", normalize_for_phonetics(candidate))
    norm_cand = re.sub(r"\s+", " ", norm_cand).strip()
    char_score = max(
        _sim(norm_span, norm_cand),
        _sim(norm_span.replace(" ", ""), norm_cand.replace(" ", "")),
    )
    return 0.62 * phon_score + 0.38 * char_score


@dataclass(frozen=True)
class CatalogEntry:
    phrase: str          # Canonical lowercase dish phrase (e.g. "veg biryani")
    display: str         # Original dish name (e.g. "Veg Biryani")
    token_count: int
    phonetic: str


class CatalogPhoneticIndex:
    """In-memory phonetic index built dynamically from active catalog dishes."""

    def __init__(self, dish_names: Iterable[str]) -> None:
        seen: set[str] = set()
        entries: list[CatalogEntry] = []
        tokens: set[str] = set()

        for raw in dish_names:
            cleaned = re.sub(r"\s+", " ", (raw or "").strip())
            if not cleaned:
                continue
            low = cleaned.lower()
            if low in seen:
                continue
            seen.add(low)
            toks = low.split()
            for t in toks:
                if len(t) >= 3:
                    tokens.add(t)
            entries.append(
                CatalogEntry(
                    phrase=low,
                    display=cleaned,
                    token_count=len(toks),
                    phonetic=phonetic_encode(low),
                )
            )

        self.entries: tuple[CatalogEntry, ...] = tuple(entries)
        self.exact_phrases: frozenset[str] = frozenset(seen)
        self.catalog_tokens: frozenset[str] = frozenset(tokens)
        self.by_token_count: dict[int, list[CatalogEntry]] = {}
        for e in entries:
            self.by_token_count.setdefault(e.token_count, []).append(e)

    def hypothesis_catalog_score(self, hypothesis: str) -> float:
        """Score an ASR hypothesis by how cleanly it grounds to catalog dishes."""
        low = re.sub(r"[^a-z0-9\s]", " ", normalize_for_phonetics(hypothesis))
        low = re.sub(r"\s+", " ", low).strip()
        if not low:
            return 0.0
        # Exact multi-word catalog phrase match gets a strong boost
        score = 0.0
        for phrase in self.exact_phrases:
            if phrase in low:
                score += 2.0 * len(phrase.split())
        # Individual catalog token matches
        for tok in low.split():
            if tok in self.catalog_tokens and tok not in _FUNCTION_WORDS:
                score += 0.5
        return score

    def correct_text(self, text: str, threshold: float = 0.78) -> str:
        """Ground noisy ASR spans in `text` to the nearest catalog dish phrase."""
        raw = (text or "").strip()
        if not raw or not self.entries:
            return raw

        words = raw.split()
        n = len(words)
        out: list[str] = []
        i = 0

        while i < n:
            matched_replacement: Optional[str] = None
            matched_len = 1

            # Try longest multi-word spans first (3 -> 2 -> 1)
            for span_len in (3, 2, 1):
                if i + span_len > n:
                    continue
                if span_len == 1:
                    candidates = self.by_token_count.get(1, [])
                else:
                    # Allow +/- 1 token boundary splits (e.g. "masala dosa" -> "masala those are")
                    candidates = [
                        e
                        for e in self.entries
                        if e.token_count >= 2 and abs(e.token_count - span_len) <= 1
                    ]
                if not candidates:
                    continue

                raw_span = " ".join(words[i : i + span_len])
                # Preserve trailing punctuation if any
                m_punct = re.match(r"^(.*?)([,?.!।]*)$", raw_span)
                core_span = (m_punct.group(1) if m_punct else raw_span).strip()
                punct = m_punct.group(2) if m_punct else ""
                low_span = re.sub(r"[^a-z0-9\s]", " ", normalize_for_phonetics(core_span))
                low_span = re.sub(r"\s+", " ", low_span).strip()

                if not low_span:
                    continue
                # Already an exact catalog phrase -> keep as-is (for Latin) or normalize Devanagari to catalog entry
                if low_span in self.exact_phrases:
                    matched_replacement = f"{low_span}{punct}" if script_of(core_span) != "latin" else raw_span
                    matched_len = span_len
                    break

                span_tokens = low_span.split()
                if span_len == 1 and (low_span in _FUNCTION_WORDS or len(low_span) < 5):
                    continue
                # For multi-word spans, require at least one non-function token OR
                # at least one token already in the catalog (prevents rewriting "want to" etc.)
                if span_len >= 2:
                    has_anchor = any(t in self.catalog_tokens for t in span_tokens)
                    non_func = sum(1 for t in span_tokens if t not in _FUNCTION_WORDS)
                    if not has_anchor and non_func < span_len:
                        continue

                best_entry: Optional[CatalogEntry] = None
                best_score = 0.0
                for entry in candidates:
                    sc = _acoustic_similarity(low_span, entry.phrase)
                    if sc > best_score:
                        best_score = sc
                        best_entry = entry

                if best_entry is not None and best_score >= threshold:
                    matched_replacement = f"{best_entry.phrase}{punct}"
                    matched_len = span_len
                    break

            if matched_replacement is not None:
                out.append(matched_replacement)
                i += matched_len
            else:
                out.append(words[i])
                i += 1

        return " ".join(out)

    def resolve(
        self,
        transcript: str,
        alternatives: Optional[list[str]] = None,
        threshold: float = 0.78,
    ) -> str:
        """Two-stage ASR correction: N-best rescoring then phonetic grounding."""
        primary = (transcript or "").strip()
        if not primary:
            return primary

        hyps = [primary]
        if alternatives:
            for alt in alternatives:
                a = (alt or "").strip()
                if a and a not in hyps:
                    hyps.append(a)

        # Stage 1: N-best rescoring against live catalog
        best_hyp = max(hyps, key=self.hypothesis_catalog_score)
        best_score = self.hypothesis_catalog_score(best_hyp)
        primary_score = self.hypothesis_catalog_score(primary)

        chosen = best_hyp if best_score > primary_score else primary

        # Stage 2: Phonetic catalog grounding on remaining noisy spans
        return self.correct_text(chosen, threshold=threshold)


@lru_cache(maxsize=8)
def _cached_index(dish_tuple: tuple[str, ...]) -> CatalogPhoneticIndex:
    return CatalogPhoneticIndex(dish_tuple)


def get_catalog_index(db: Optional[Session]) -> Optional[CatalogPhoneticIndex]:
    """Load and cache the phonetic index from the active Dish table."""
    if db is None:
        return None
    try:
        from app.db.models import Dish

        rows = db.query(Dish.name).filter(Dish.is_available.is_(True)).distinct().all()
        names = tuple(sorted({r[0] for r in rows if r and r[0]}))
        if not names:
            return None
        return _cached_index(names)
    except Exception:
        return None


def correct_asr_utterance(
    transcript: str,
    db: Optional[Session] = None,
    alternatives: Optional[list[str]] = None,
) -> str:
    """Correct an ASR utterance using N-best rescoring + catalog phonetic grounding."""
    idx = get_catalog_index(db)
    if idx is None:
        return transcript
    return idx.resolve(transcript, alternatives=alternatives)
