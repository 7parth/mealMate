"""Benchmark faster-whisper `base`, `small`, and `medium` (int8, CPU) on local recordings.

Usage:
    cd backend
    .\\.venv\\Scripts\\python.exe -m app.agent.eval.benchmark_whisper_models
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import time
from typing import Any

from app.agent.asr_provider import LocalWhisperAsrProvider, build_whisper_bias_prompt


def _word_error_rate(ref: str, hyp: str) -> float:
    r = ref.lower().split()
    h = hyp.lower().split()
    if not r:
        return 0.0 if not h else 1.0
    dp = list(range(len(h) + 1))
    for i, rw in enumerate(r, 1):
        prev, dp[0] = dp[0], i
        for j, hw in enumerate(h, 1):
            cur = dp[j]
            dp[j] = prev if rw == hw else 1 + min(prev, dp[j], dp[j - 1])
            prev = cur
    return dp[-1] / len(r)

RECORDINGS_DIR = Path(__file__).resolve().parent / "local_recordings"
CATALOG_PATH = Path(__file__).resolve().parent / "eval_catalog.json"
MODELS = ("base", "small", "medium")


def _load_samples() -> list[dict[str, Any]]:
    if not RECORDINGS_DIR.exists():
        return []
    samples: list[dict[str, Any]] = []
    for meta_path in sorted(RECORDINGS_DIR.glob("*.json")):
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        truth = str(meta.get("true_transcript") or "").strip()
        if not truth:
            continue
        audio_path = None
        for ext in (".webm", ".wav", ".mp3", ".m4a"):
            cand = meta_path.with_suffix(ext)
            if cand.exists():
                audio_path = cand
                break
        if audio_path is None:
            continue
        samples.append(
            {
                "id": meta_path.stem,
                "audio_path": audio_path,
                "language": str(meta.get("language") or "en-IN"),
                "true_transcript": truth,
            }
        )
    return samples


def _load_dish_names() -> list[str]:
    if not CATALOG_PATH.exists():
        return []
    try:
        raw = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return [str(x.get("display") or x.get("name") or "") for x in raw if isinstance(x, dict)][:60]
        if isinstance(raw, dict):
            return [str(x.get("display") or x.get("name") or "") for x in raw.get("dishes", [])][:60]
    except Exception:
        pass
    return []


def main() -> None:
    samples = _load_samples()
    if not samples:
        print(f"No labeled recordings found in {RECORDINGS_DIR}.")
        print("Record dish-name utterances in en/hi/mr (with ENABLE_DEV_AUDIO_LOG=1) and label them first.")
        return

    dish_names = [d for d in _load_dish_names() if d]
    bias_prompt = build_whisper_bias_prompt(catalog_names=dish_names)

    for model_size in MODELS:
        # Reset cached singleton so each model size loads cleanly
        LocalWhisperAsrProvider._model = None
        LocalWhisperAsrProvider._loaded_size = None
        provider = LocalWhisperAsrProvider(model_size=model_size)
        t_load0 = time.perf_counter()
        provider._get_model()
        load_s = time.perf_counter() - t_load0

        exact = 0
        wer_sum = 0.0
        total_ms = 0.0
        for s in samples:
            audio_bytes = Path(s["audio_path"]).read_bytes()
            t0 = time.perf_counter()
            res = provider.transcribe(
                audio_bytes=audio_bytes,
                filename=s["audio_path"].name,
                language=s["language"],
                bias_prompt=bias_prompt,
            )
            dt_ms = (time.perf_counter() - t0) * 1000.0
            total_ms += dt_ms
            hyp = res.transcript.strip()
            ref = s["true_transcript"].strip()
            if hyp.lower() == ref.lower():
                exact += 1
            wer_sum += _word_error_rate(ref, hyp)

        n = len(samples)
        print(
            f"model={model_size} | n={n} | load={load_s:.2f}s | "
            f"avg_ms={total_ms / n:.1f}ms | exact={exact / n:.1%} | avg_wer={wer_sum / n:.3f}"
        )


if __name__ == "__main__":
    main()
