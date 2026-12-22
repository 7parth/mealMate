"""Fast CLI labeling & speaker-disjoint dev/test splitter for local recordings."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

RECORDINGS_DIR = Path(__file__).resolve().parent / "local_recordings"
MANIFEST_PATH = RECORDINGS_DIR / "recordings.jsonl"


def label_interactive() -> None:
    if not MANIFEST_PATH.exists():
        print(f"No recordings found at {MANIFEST_PATH}")
        return
    rows = [json.loads(l) for l in MANIFEST_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    changed = 0
    for r in rows:
        if r.get("true_transcript"):
            continue
        print(f"\n[{r['id']}] lang={r.get('language')} speaker={r.get('speaker_id')} noise={r.get('noise_env')}")
        print(f"  ASR top-1 : {r.get('asr_text')}")
        print(f"  Corrected : {r.get('corrected_text')}")
        print(f"  Alts      : {r.get('alternatives')}")
        truth = input("  True transcript (Enter=accept corrected, 's'=skip, 'q'=quit): ").strip()
        if truth.lower() == "q":
            break
        if truth.lower() == "s":
            continue
        r["true_transcript"] = r.get("corrected_text") or r.get("asr_text") if truth == "" else truth
        spk = input(f"  Speaker ID [{r.get('speaker_id', 'anon_1')}]: ").strip()
        if spk:
            r["speaker_id"] = spk
        changed += 1

    if changed:
        with MANIFEST_PATH.open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Updated {changed} recordings.")


def split_by_speaker(test_ratio: float = 0.5) -> None:
    if not MANIFEST_PATH.exists():
        print(f"No recordings found at {MANIFEST_PATH}")
        return
    rows = [
        json.loads(l)
        for l in MANIFEST_PATH.read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]
    labeled = [r for r in rows if r.get("true_transcript")]
    dev_rows: list[dict] = []
    test_rows: list[dict] = []

    for r in labeled:
        spk = str(r.get("speaker_id") or "anon_1")
        # Deterministic speaker hash -> speaker-disjoint dev/test split
        h = int(hashlib.sha256(spk.encode("utf-8")).hexdigest(), 16) % 100
        bucket = test_rows if h < int(test_ratio * 100) else dev_rows
        bucket.append({
            "id": r["id"],
            "slice": r.get("noise_env", "real_audio"),
            "lang": r.get("language", "en-IN"),
            "speaker_id": spk,
            "asr_text": r.get("asr_text", ""),
            "reference_text": r["true_transcript"],
            "alternatives": r.get("alternatives") or [],
            "entities": [],
            "clean": (r.get("asr_text", "").strip().lower() == r["true_transcript"].strip().lower()),
        })

    (RECORDINGS_DIR / "real_dev.jsonl").write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in dev_rows) + ("\n" if dev_rows else ""),
        encoding="utf-8",
    )
    (RECORDINGS_DIR / "real_test_frozen.jsonl").write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in test_rows) + ("\n" if test_rows else ""),
        encoding="utf-8",
    )
    print(f"Speaker-disjoint split: dev={len(dev_rows)}, frozen_test={len(test_rows)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", action="store_true", help="Split labeled recordings by speaker into dev/test")
    args = parser.parse_args()
    if args.split:
        split_by_speaker()
    else:
        label_interactive()
