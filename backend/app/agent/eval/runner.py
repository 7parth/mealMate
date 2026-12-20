"""ASR Post-Correction Evaluation Runner (Phase 0).

Reports:
  - Entity WER, Entity Recall, Entity Precision
  - Overall WER (safety metric: must not rise after correction)
  - Translit-aware Overall WER (indic-asr-bench style consonant skeleton match)
  - Edit footprint (% of tokens changed)
  - False-correction rate on clean utterances (clean=true)
  - Latency p50 / p95 (ms)
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import statistics
import time
from typing import Callable, Optional


EVAL_DIR = Path(__file__).resolve().parent
DEFAULT_GOLD_PATH = EVAL_DIR / "asr_gold.jsonl"
DEFAULT_CATALOG_PATH = EVAL_DIR / "eval_catalog.json"

# Minimal ITRANS-style Devanagari -> Latin table for translit-aware WER scoring
_DEV_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
    "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
    "ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
    "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
    "ं": "n", "ँ": "n", "ः": "h", "्": "",
}

_DEV_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "ळ": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    "क़": "k", "ख़": "kh", "ग़": "g", "ज़": "z", "फ़": "f",
    "ड़": "d", "ढ़": "dh", "य़": "y",
}


def _devanagari_to_itrans(word: str) -> str:
    out: list[str] = []
    i = 0
    n = len(word)
    while i < n:
        ch = word[i]
        # Handle nukta ligature (e.g. फ + ़ -> फ़)
        if i + 1 < n and word[i + 1] == "़" and (ch + "़") in _DEV_CONSONANTS:
            out.append(_DEV_CONSONANTS[ch + "़"])
            i += 2
            continue
        if ch in _DEV_CONSONANTS:
            out.append(_DEV_CONSONANTS[ch])
            # Inherent 'a' if next char is not a matra or virama
            if i + 1 < n and (word[i + 1] in _DEV_VOWELS):
                pass
            else:
                out.append("a")
        elif ch in _DEV_VOWELS:
            out.append(_DEV_VOWELS[ch])
        elif ch.isalnum():
            out.append(ch.lower())
        i += 1
    return "".join(out)


def consonant_skeleton(token: str) -> str:
    """Indic-ASR-Bench style consonant skeleton for translit-aware scoring.

    ITRANS romanisation for Devanagari, fold ph/f, w/v, z/j, drop vowels,
    collapse consecutive duplicates.
    """
    t = (token or "").strip().lower()
    if any("\u0900" <= c <= "\u097f" for c in t):
        t = _devanagari_to_itrans(t)
    t = re.sub(r"[^a-z0-9]", "", t)
    if not t:
        return ""
    t = t.replace("ph", "f").replace("w", "v").replace("z", "j").replace("q", "k")
    t = re.sub(r"[aeiouyh]", "", t)
    t = re.sub(r"(.)\1+", r"\1", t)
    return t


def _tokens_match(hyp_tok: str, ref_tok: str, translit_aware: bool = False) -> bool:
    h = re.sub(r"[^\w\u0900-\u097f]", "", hyp_tok.lower())
    r = re.sub(r"[^\w\u0900-\u097f]", "", ref_tok.lower())
    if h == r:
        return True
    if not translit_aware:
        return False
    sk_h = consonant_skeleton(h)
    sk_r = consonant_skeleton(r)
    if len(sk_h) < 2 or len(sk_r) < 2:
        return False
    return sk_h == sk_r


def _word_edit_distance(
    ref_tokens: list[str],
    hyp_tokens: list[str],
    translit_aware: bool = False,
) -> int:
    n, m = len(ref_tokens), len(hyp_tokens)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = 0 if _tokens_match(hyp_tokens[j - 1], ref_tokens[i - 1], translit_aware) else 1
            dp[i][j] = min(
                dp[i - 1][j] + 1,
                dp[i][j - 1] + 1,
                dp[i - 1][j - 1] + cost,
            )
    return dp[n][m]


def _tokenize(text: str) -> list[str]:
    return [t for t in re.split(r"\s+", (text or "").strip()) if t]


def _entity_present(entity: str, text: str, translit_aware: bool = False) -> bool:
    ent_toks = _tokenize(entity)
    txt_toks = _tokenize(text)
    if not ent_toks or not txt_toks:
        return False
    k = len(ent_toks)
    for i in range(len(txt_toks) - k + 1):
        if all(_tokens_match(txt_toks[i + j], ent_toks[j], translit_aware) for j in range(k)):
            return True
    return False


def load_gold(path: Path = DEFAULT_GOLD_PATH) -> list[dict]:
    rows: list[dict] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def load_eval_catalog(path: Path = DEFAULT_CATALOG_PATH) -> list[str]:
    return json.loads(path.read_text(encoding="utf-8"))


def evaluate_corrector(
    corrector_fn: Callable[[str, Optional[list[str]], Optional[dict]], str],
    rows: Optional[list[dict]] = None,
    translit_aware: bool = True,
) -> dict:
    """Run full Phase 0 evaluation metrics on `corrector_fn`."""
    if rows is None:
        rows = load_gold()

    total_ref_words = 0
    raw_word_edits = 0
    corr_word_edits = 0
    corr_translit_edits = 0

    total_entity_tokens = 0
    corr_entity_edits = 0
    tp_entities = 0
    fn_entities = 0
    fp_entities = 0

    total_asr_tokens = 0
    changed_tokens = 0

    clean_total = 0
    clean_false_edits = 0
    latencies_ms: list[float] = []

    by_slice: dict[str, dict] = {}

    for row in rows:
        asr = row["asr_text"]
        ref = row["reference_text"]
        alts = row.get("alternatives")
        dlg = row.get("dialogue_state")
        entities = row.get("entities") or []
        slc = row.get("slice", "general")
        is_clean = bool(row.get("clean", False))

        t0 = time.perf_counter()
        hyp = corrector_fn(asr, alts, dlg)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        ref_toks = _tokenize(ref)
        asr_toks = _tokenize(asr)
        hyp_toks = _tokenize(hyp)

        n_ref = max(1, len(ref_toks))
        total_ref_words += len(ref_toks)
        d_raw = _word_edit_distance(ref_toks, asr_toks, translit_aware=False)
        d_corr = _word_edit_distance(ref_toks, hyp_toks, translit_aware=False)
        d_trans = _word_edit_distance(ref_toks, hyp_toks, translit_aware=translit_aware)

        raw_word_edits += d_raw
        corr_word_edits += d_corr
        corr_translit_edits += d_trans

        # Edit footprint: token edits between raw ASR and corrected text
        total_asr_tokens += max(1, len(asr_toks))
        changed_tokens += _word_edit_distance(asr_toks, hyp_toks, translit_aware=False)

        if is_clean:
            clean_total += 1
            if " ".join(hyp_toks).lower() != " ".join(asr_toks).lower():
                clean_false_edits += 1

        # Entity metrics
        s_bucket = by_slice.setdefault(
            slc,
            {
                "count": 0,
                "ref_words": 0,
                "raw_edits": 0,
                "corr_edits": 0,
                "translit_edits": 0,
                "ent_total": 0,
                "ent_tp": 0,
                "clean_total": 0,
                "clean_false": 0,
            },
        )
        s_bucket["count"] += 1
        s_bucket["ref_words"] += len(ref_toks)
        s_bucket["raw_edits"] += d_raw
        s_bucket["corr_edits"] += d_corr
        s_bucket["translit_edits"] += d_trans
        if is_clean:
            s_bucket["clean_total"] += 1
            if " ".join(hyp_toks).lower() != " ".join(asr_toks).lower():
                s_bucket["clean_false"] += 1

        for ent in entities:
            ent_toks = _tokenize(ent)
            total_entity_tokens += len(ent_toks)
            s_bucket["ent_total"] += 1
            if _entity_present(ent, hyp, translit_aware=translit_aware):
                tp_entities += 1
                s_bucket["ent_tp"] += 1
            else:
                fn_entities += 1
                corr_entity_edits += len(ent_toks)

    # Approximate entity precision: penalize false edits on clean utterances as FP entities
    fp_entities = clean_false_edits

    p50 = statistics.median(latencies_ms) if latencies_ms else 0.0
    p95 = (
        sorted(latencies_ms)[min(len(latencies_ms) - 1, int(0.95 * len(latencies_ms)))]
        if latencies_ms
        else 0.0
    )

    entity_recall = tp_entities / max(1, tp_entities + fn_entities)
    entity_precision = tp_entities / max(1, tp_entities + fp_entities)

    slice_summary = {}
    for slc, b in sorted(by_slice.items()):
        slice_summary[slc] = {
            "count": b["count"],
            "raw_wer": round(b["raw_edits"] / max(1, b["ref_words"]), 4),
            "wer": round(b["corr_edits"] / max(1, b["ref_words"]), 4),
            "translit_wer": round(b["translit_edits"] / max(1, b["ref_words"]), 4),
            "entity_recall": round(b["ent_tp"] / max(1, b["ent_total"]), 4) if b["ent_total"] else None,
            "false_correction_rate": round(b["clean_false"] / max(1, b["clean_total"]), 4) if b["clean_total"] else None,
        }

    return {
        "utterances": len(rows),
        "raw_wer": round(raw_word_edits / max(1, total_ref_words), 4),
        "overall_wer": round(corr_word_edits / max(1, total_ref_words), 4),
        "translit_wer": round(corr_translit_edits / max(1, total_ref_words), 4),
        "entity_wer": round(corr_entity_edits / max(1, total_entity_tokens), 4),
        "entity_recall": round(entity_recall, 4),
        "entity_precision": round(entity_precision, 4),
        "edit_footprint": round(changed_tokens / max(1, total_asr_tokens), 4),
        "false_correction_rate": round(clean_false_edits / max(1, clean_total), 4),
        "latency_p50_ms": round(p50, 3),
        "latency_p95_ms": round(p95, 3),
        "by_slice": slice_summary,
    }


def format_markdown_report(title: str, report: dict) -> str:
    lines = [
        f"# {title}",
        "",
        f"- **Utterances:** {report['utterances']}",
        f"- **Raw ASR WER:** {report['raw_wer']:.4f}",
        f"- **Post-Correction Overall WER:** {report['overall_wer']:.4f}",
        f"- **Translit-Aware WER:** {report['translit_wer']:.4f}",
        f"- **Entity WER:** {report['entity_wer']:.4f}",
        f"- **Entity Recall:** {report['entity_recall']:.4f}",
        f"- **Entity Precision:** {report['entity_precision']:.4f}",
        f"- **Edit Footprint:** {report['edit_footprint']:.4f}",
        f"- **False-Correction Rate (Clean):** {report['false_correction_rate']:.4f}",
        f"- **Latency (p50 / p95):** {report['latency_p50_ms']:.3f} ms / {report['latency_p95_ms']:.3f} ms",
        "",
        "## Per-Slice Breakdown",
        "",
        "| Slice | N | Raw WER | WER | Translit WER | Entity Recall | False-Edit Rate |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for slc, m in report["by_slice"].items():
        er = f"{m['entity_recall']:.4f}" if m["entity_recall"] is not None else "—"
        fc = f"{m['false_correction_rate']:.4f}" if m["false_correction_rate"] is not None else "—"
        lines.append(
            f"| `{slc}` | {m['count']} | {m['raw_wer']:.4f} | {m['wer']:.4f} | {m['translit_wer']:.4f} | {er} | {fc} |"
        )
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    from app.agent.asr_corrector import CatalogPhoneticIndex

    catalog = load_eval_catalog()
    idx = CatalogPhoneticIndex(catalog)
    res = evaluate_corrector(lambda text, alts, _dlg: idx.resolve(text, alternatives=alts))
    md = format_markdown_report("ASR Post-Correction Baseline (Phase 0)", res)
    (EVAL_DIR / "BASELINE.md").write_text(md, encoding="utf-8")
    print(md)
