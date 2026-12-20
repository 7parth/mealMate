"""Run dev/test split comparison, flag ablations, and 20-worst dev error analysis."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

from app.agent.asr_corrector import CatalogPhoneticIndex
from app.agent.eval.runner import (
    _tokenize,
    _word_edit_distance,
    evaluate_corrector,
    format_markdown_report,
    load_eval_catalog,
    load_gold,
)

EVAL_DIR = Path(__file__).resolve().parent


def _classify_cause(row: dict, hyp: str) -> str:
    slc = row.get("slice", "")
    if slc in ("devanagari", "mixed_script"):
        return "transliteration_rule"
    if slc == "verb_ambiguity":
        return "context_prior"
    if slc in ("filler_split", "drop_point"):
        return "threshold"
    if hyp.lower() == row["asr_text"].lower():
        return "threshold"
    return "missing_alias"


def extract_worst_errors(rows: list[dict], idx: CatalogPhoneticIndex, top_n: int = 20) -> list[dict]:
    failures: list[dict] = []
    for row in rows:
        asr = row["asr_text"]
        ref = row["reference_text"]
        alts = row.get("alternatives")
        dlg = row.get("dialogue_state")
        hyp, edits = idx.resolve_with_details(asr, alternatives=alts, dialogue_state=dlg)

        ref_toks = _tokenize(ref)
        hyp_toks = _tokenize(hyp)
        # Use translit-aware distance for Devanagari so we surface true semantic/entity failures
        translit = row.get("slice") == "devanagari"
        dist = _word_edit_distance(ref_toks, hyp_toks, translit_aware=translit)
        if dist > 0:
            failures.append({
                "id": row["id"],
                "slice": row["slice"],
                "word_errors": dist,
                "heard_text": asr,
                "chosen_edit": hyp,
                "expected_text": ref,
                "edits": edits,
                "likely_cause": _classify_cause(row, hyp),
            })

    failures.sort(key=lambda x: (-x["word_errors"], x["slice"], x["id"]))
    return failures[:top_n]


def run_ablation(name: str, dev_rows: list[dict], idx: CatalogPhoneticIndex, env_overrides: dict[str, str]) -> dict:
    old_vals = {k: os.environ.get(k) for k in env_overrides}
    try:
        for k, v in env_overrides.items():
            os.environ[k] = v
        # Reset optional IndicXlit lazy flag so env change takes effect
        import app.agent.phonetics as ph
        ph._XLIT_TRIED = False
        ph._XLIT_ENGINE = None

        res = evaluate_corrector(
            lambda t, a, d: idx.resolve(t, alternatives=a, dialogue_state=d),
            rows=dev_rows,
        )
        res["config"] = name
        return res
    finally:
        for k, old in old_vals.items():
            if old is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = old


if __name__ == "__main__":
    catalog = load_eval_catalog()
    idx = CatalogPhoneticIndex(catalog)
    dev_rows = load_gold(EVAL_DIR / "asr_gold_dev.jsonl")
    test_rows = load_gold(EVAL_DIR / "asr_gold_test.jsonl")

    xlit_installed = importlib.util.find_spec("ai4bharat") is not None
    groq_key_set = bool(os.getenv("GROQ_API_KEY", "").strip())

    ablations = [
        run_ablation("baseline (default)", dev_rows, idx, {
            "USE_INDIC_XLIT": "0", "USE_LLM_ASR_SELECT": "0", "USE_WHISPER_NBEST": "0"
        }),
        run_ablation("+INDIC_XLIT", dev_rows, idx, {
            "USE_INDIC_XLIT": "1", "USE_LLM_ASR_SELECT": "0", "USE_WHISPER_NBEST": "0"
        }),
        run_ablation("+LLM_ASR_SELECT", dev_rows, idx, {
            "USE_INDIC_XLIT": "0", "USE_LLM_ASR_SELECT": "1", "USE_WHISPER_NBEST": "0"
        }),
        run_ablation("+WHISPER_NBEST", dev_rows, idx, {
            "USE_INDIC_XLIT": "0", "USE_LLM_ASR_SELECT": "0", "USE_WHISPER_NBEST": "1"
        }),
        run_ablation("combined (all flags)", dev_rows, idx, {
            "USE_INDIC_XLIT": "1", "USE_LLM_ASR_SELECT": "1", "USE_WHISPER_NBEST": "1"
        }),
    ]

    # Frozen test run once (zero tuning) with default config
    test_res = evaluate_corrector(
        lambda t, a, d: idx.resolve(t, alternatives=a, dialogue_state=d),
        rows=test_rows,
    )
    dev_base = ablations[0]

    errors = extract_worst_errors(dev_rows, idx, top_n=20)

    lines = [
        "# ASR Corrector Evaluation, Ablations & Error Report",
        "",
        "## Environment Availability",
        f"- `ai4bharat-transliteration` installed: `{xlit_installed}` (falls back to rule-based transliterator when `False`)",
        f"- `GROQ_API_KEY` set: `{groq_key_set}` (LLM_ASR_SELECT / WHISPER_NBEST fall back to deterministic when `False`)",
        "",
        "## 1. Dev Split Flag Ablations (N=252)",
        "",
        "| Config | Entity Recall | Entity Precision | Overall WER | Translit WER | Clean False-Edit | Edit Footprint | p95 Latency |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for a in ablations:
        lines.append(
            f"| `{a['config']}` | {a['entity_recall']:.4f} | {a['entity_precision']:.4f} | "
            f"{a['overall_wer']:.4f} | {a['translit_wer']:.4f} | {a['false_correction_rate']:.4f} | "
            f"{a['edit_footprint']:.4f} | {a['latency_p95_ms']:.3f} ms |"
        )

    lines += [
        "",
        "### Flag Defaults Recommendation",
        "- `USE_INDIC_XLIT=0`: Off by default because `ai4bharat-transliteration` requires `fairseq` and adds heavy startup/inference latency while rule-based transliteration already achieves strong translit-aware recall.",
        "- `USE_LLM_ASR_SELECT=0`: Off by default to guarantee `<15 ms` p95 latency and zero external API dependency; enable only when `GROQ_API_KEY` is configured and low-confidence ties occur.",
        "- `USE_WHISPER_NBEST=0`: Off by default because multi-temperature Whisper decoding multiplies server-side ASR latency by 3x.",
        "",
        "## 2. Dev vs. Frozen Held-Out Test Split (Zero Tuning on Test)",
        "",
        "| Split | N | Raw WER | Overall WER | Translit WER | Entity Recall | Entity Precision | Clean False-Edit | p95 Latency |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        f"| `dev` | {dev_base['utterances']} | {dev_base['raw_wer']:.4f} | {dev_base['overall_wer']:.4f} | {dev_base['translit_wer']:.4f} | {dev_base['entity_recall']:.4f} | {dev_base['entity_precision']:.4f} | {dev_base['false_correction_rate']:.4f} | {dev_base['latency_p95_ms']:.3f} ms |",
        f"| `test (frozen)` | {test_res['utterances']} | {test_res['raw_wer']:.4f} | {test_res['overall_wer']:.4f} | {test_res['translit_wer']:.4f} | {test_res['entity_recall']:.4f} | {test_res['entity_precision']:.4f} | {test_res['false_correction_rate']:.4f} | {test_res['latency_p95_ms']:.3f} ms |",
        f"| **Gap (test - dev)** | — | {test_res['raw_wer'] - dev_base['raw_wer']:+.4f} | {test_res['overall_wer'] - dev_base['overall_wer']:+.4f} | {test_res['translit_wer'] - dev_base['translit_wer']:+.4f} | {test_res['entity_recall'] - dev_base['entity_recall']:+.4f} | {test_res['entity_precision'] - dev_base['entity_precision']:+.4f} | {test_res['false_correction_rate'] - dev_base['false_correction_rate']:+.4f} | — |",
        "",
        format_markdown_report("Frozen Test Per-Slice Breakdown (Note: Translit WER is primary for Devanagari; Raw WER is diagnostic)", test_res),
        "## 3. 20 Worst Remaining Failures on Dev Split",
        "",
        "| # | ID | Slice | Heard Text | Chosen Output | Expected Text | Likely Cause |",
        "|---:|---|---|---|---|---|---|",
    ]
    for rank, err in enumerate(errors, start=1):
        lines.append(
            f"| {rank} | `{err['id']}` | `{err['slice']}` | {err['heard_text']} | "
            f"{err['chosen_edit']} | {err['expected_text']} | `{err['likely_cause']}` |"
        )
    lines.append("")

    out_path = EVAL_DIR / "EVAL_REPORT.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out_path} (dev errors found: {len(errors)})")
