# ASR Post-Correction Baseline (Phase 0)

- **Utterances:** 340
- **Raw ASR WER:** 0.2364
- **Post-Correction Overall WER:** 0.1485
- **Translit-Aware WER:** 0.1037
- **Entity WER:** 0.0701
- **Entity Recall:** 0.9302
- **Entity Precision:** 0.9689
- **Edit Footprint:** 0.2231
- **False-Correction Rate (Clean):** 0.1875
- **Latency (p50 / p95):** 5.516 ms / 15.760 ms

## Per-Slice Breakdown

| Slice | N | Raw WER | WER | Translit WER | Entity Recall | False-Edit Rate |
|---|---:|---:|---:|---:|---:|---:|
| `clean` | 48 | 0.0000 | 0.0526 | 0.0526 | 1.0000 | 0.1875 |
| `dabba_menu` | 45 | 0.2338 | 0.0866 | 0.0866 | 1.0000 | — |
| `devanagari` | 45 | 0.0000 | 0.0000 | 0.0000 | 0.7333 | — |
| `dish` | 60 | 0.2778 | 0.0648 | 0.0648 | 1.0000 | — |
| `drop_point` | 36 | 0.1935 | 0.1613 | 0.1613 | 1.0000 | — |
| `filler_split` | 36 | 0.5000 | 0.0938 | 0.0938 | 0.9167 | — |
| `mixed_script` | 30 | 0.5000 | 0.5000 | 0.0476 | 0.8000 | — |
| `verb_ambiguity` | 40 | 0.3226 | 0.3548 | 0.3548 | 1.0000 | — |
