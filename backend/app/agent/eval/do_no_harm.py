"""Do-No-Harm Evaluation Runner for Public Benchmarks (Svarah / LAHAJA / HingCoS).

Data must remain outside the repo under `backend/app/agent/eval/external/`
(gitignored) after the user accepts each dataset's license terms.

Reports ONLY:
  - Edit rate (% of utterances/tokens modified)
  - WER delta vs no correction (must be <= 0.0)
Entity recall is intentionally NOT reported on out-of-domain benchmarks.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Optional

from app.agent.asr_corrector import CatalogPhoneticIndex
from app.agent.eval.runner import _tokenize, _word_edit_distance, load_eval_catalog

EXTERNAL_DIR = Path(__file__).resolve().parent / "external"
DATASETS = {
    "svarah": EXTERNAL_DIR / "svarah.jsonl",
    "lahaja": EXTERNAL_DIR / "lahaja.jsonl",
    "hingcos": EXTERNAL_DIR / "hingcos.jsonl",
}


def run_do_no_harm(rows: list[dict], idx: CatalogPhoneticIndex, name: str) -> dict:
    total_ref_words = 0
    raw_edits = 0
    corr_edits = 0
    total_tokens = 0
    changed_tokens = 0
    utts_changed = 0

    for row in rows:
        asr = row.get("asr_text") or row.get("text") or ""
        ref = row.get("reference_text") or row.get("ref") or asr
        hyp = idx.resolve(asr)

        ref_toks = _tokenize(ref)
        asr_toks = _tokenize(asr)
        hyp_toks = _tokenize(hyp)

        total_ref_words += max(1, len(ref_toks))
        raw_edits += _word_edit_distance(ref_toks, asr_toks)
        corr_edits += _word_edit_distance(ref_toks, hyp_toks)

        total_tokens += max(1, len(asr_toks))
        tok_diff = _word_edit_distance(asr_toks, hyp_toks)
        changed_tokens += tok_diff
        if tok_diff > 0:
            utts_changed += 1

    raw_wer = raw_edits / max(1, total_ref_words)
    corr_wer = corr_edits / max(1, total_ref_words)
    return {
        "dataset": name,
        "utterances": len(rows),
        "raw_wer": round(raw_wer, 4),
        "corrected_wer": round(corr_wer, 4),
        "wer_delta": round(corr_wer - raw_wer, 4),
        "token_edit_rate": round(changed_tokens / max(1, total_tokens), 4),
        "utterance_edit_rate": round(utts_changed / max(1, len(rows)), 4),
    }


def _load_jsonl(path: Path, limit: Optional[int] = None) -> list[dict]:
    rows: list[dict] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
                if limit and len(rows) >= limit:
                    break
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true", help="Run smoke check on synthetic OOD sentences")
    parser.add_argument("--limit", type=int, default=500)
    args = parser.parse_args()

    idx = CatalogPhoneticIndex(load_eval_catalog())
    found_any = False
    for name, path in DATASETS.items():
        if path.exists():
            found_any = True
            rows = _load_jsonl(path, limit=args.limit)
            print(json.dumps(run_do_no_harm(rows, idx, name)))

    if not found_any:
        print(
            "No external benchmark files found in backend/app/agent/eval/external/ "
            "(accept dataset terms and place svarah.jsonl / lahaja.jsonl / hingcos.jsonl there)."
        )
        if args.smoke:
            ood_smoke = [
                {"asr_text": "please book a cab to the airport tomorrow morning", "reference_text": "please book a cab to the airport tomorrow morning"},
                {"asr_text": "what is the weather forecast in pune today", "reference_text": "what is the weather forecast in pune today"},
                {"asr_text": "kal subah nau baje meeting schedule karna hai", "reference_text": "kal subah nau baje meeting schedule karna hai"},
                {"asr_text": "मला उद्या सकाळी ट्रेनचे तिकीट हवे आहे", "reference_text": "मला उद्या सकाळी ट्रेनचे तिकीट हवे आहे"},
            ]
            print("Smoke OOD check:", json.dumps(run_do_no_harm(ood_smoke, idx, "ood_smoke")))
