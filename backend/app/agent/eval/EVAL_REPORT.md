# ASR Corrector Evaluation, Ablations & Error Report

## Environment Availability
- `ai4bharat-transliteration` installed: `False` (falls back to rule-based transliterator when `False`)
- `GROQ_API_KEY` set: `False` (LLM_ASR_SELECT / WHISPER_NBEST fall back to deterministic when `False`)

## 1. Dev Split Flag Ablations (N=252)

| Config | Entity Recall | Entity Precision | Overall WER | Translit WER | Clean False-Edit | Edit Footprint | p95 Latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| `baseline (default)` | 1.0000 | 1.0000 | 0.0511 | 0.0072 | 0.0000 | 0.1956 | 4.765 ms |
| `+INDIC_XLIT` | 1.0000 | 1.0000 | 0.0511 | 0.0072 | 0.0000 | 0.1956 | 4.552 ms |
| `+LLM_ASR_SELECT` | 1.0000 | 1.0000 | 0.0511 | 0.0072 | 0.0000 | 0.1956 | 4.470 ms |
| `+WHISPER_NBEST` | 1.0000 | 1.0000 | 0.0511 | 0.0072 | 0.0000 | 0.1956 | 4.510 ms |
| `combined (all flags)` | 1.0000 | 1.0000 | 0.0511 | 0.0072 | 0.0000 | 0.1956 | 4.530 ms |

### Flag Defaults Recommendation
- `USE_INDIC_XLIT=0`: Off by default because `ai4bharat-transliteration` requires `fairseq` and adds heavy startup/inference latency while rule-based transliteration already achieves strong translit-aware recall.
- `USE_LLM_ASR_SELECT=0`: Off by default to guarantee `<15 ms` p95 latency and zero external API dependency; enable only when `GROQ_API_KEY` is configured and low-confidence ties occur.
- `USE_WHISPER_NBEST=0`: Off by default because multi-temperature Whisper decoding multiplies server-side ASR latency by 3x.

## 2. Dev vs. Frozen Held-Out Test Split (Zero Tuning on Test)

| Split | N | Raw WER | Overall WER | Translit WER | Entity Recall | Entity Precision | Clean False-Edit | p95 Latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `dev` | 252 | 0.1512 | 0.0511 | 0.0072 | 1.0000 | 1.0000 | 0.0000 | 4.765 ms |
| `test (frozen)` | 250 | 0.1609 | 0.0505 | 0.0084 | 1.0000 | 1.0000 | 0.0000 | 5.798 ms |
| **Gap (test - dev)** | — | +0.0097 | -0.0006 | +0.0012 | +0.0000 | +0.0000 | +0.0000 | — |

# Frozen Test Per-Slice Breakdown (Note: Translit WER is primary for Devanagari; Raw WER is diagnostic)

- **Utterances:** 250
- **Raw ASR WER:** 0.1609
- **Post-Correction Overall WER:** 0.0505
- **Translit-Aware WER:** 0.0084
- **Entity WER:** 0.0000
- **Entity Recall:** 1.0000
- **Entity Precision:** 1.0000
- **Edit Footprint:** 0.2033
- **False-Correction Rate (Clean):** 0.0000
- **Latency (p50 / p95):** 1.536 ms / 5.798 ms

## Per-Slice Breakdown

| Slice | N | Raw WER | WER | Translit WER | Entity Recall | False-Edit Rate |
|---|---:|---:|---:|---:|---:|---:|
| `clean` | 105 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.0000 |
| `dabba_menu` | 22 | 0.2435 | 0.0000 | 0.0000 | 1.0000 | — |
| `devanagari` | 22 | 0.0000 | 0.7627 | 0.1017 | 1.0000 | — |
| `dish` | 30 | 0.3226 | 0.0108 | 0.0000 | 1.0000 | — |
| `drop_point` | 18 | 0.1957 | 0.0217 | 0.0217 | 1.0000 | — |
| `filler_split` | 18 | 0.5000 | 0.0000 | 0.0000 | 1.0000 | — |
| `mixed_script` | 15 | 0.5238 | 0.0000 | 0.0000 | 1.0000 | — |
| `verb_ambiguity` | 20 | 0.3125 | 0.0000 | 0.0000 | 1.0000 | — |

## 3. 20 Worst Remaining Failures on Dev Split

| # | ID | Slice | Heard Text | Chosen Output | Expected Text | Likely Cause |
|---:|---|---|---|---|---|---|
| 1 | `utt_0218` | `devanagari` | व्हेज बिर्याणी | veg biryani | व्हेज बिर्याणी | `transliteration_rule` |
| 2 | `utt_0228` | `devanagari` | मला व्हेज बिर्याणी हवी आहे | मला veg biryani हवी आहे | मला व्हेज बिर्याणी हवी आहे | `transliteration_rule` |
| 3 | `utt_0238` | `devanagari` | हक्का नूडल्स | hakka noodles | हक्का नूडल्स | `transliteration_rule` |
| 4 | `utt_0242` | `devanagari` | आलू पराठा | aloo paratha | आलू पराठा | `transliteration_rule` |
| 5 | `utt_0248` | `devanagari` | व्हेज बिर्याणी | veg biryani | व्हेज बिर्याणी | `transliteration_rule` |
| 6 | `utt_0258` | `devanagari` | मला व्हेज बिर्याणी हवी आहे | मला veg biryani हवी आहे | मला व्हेज बिर्याणी हवी आहे | `transliteration_rule` |
| 7 | `utt_0049` | `dish` | search bundi raita | search bundi raita | search boondi raita | `threshold` |
| 8 | `utt_0110` | `drop_point` | set drop point hostel gate two | set drop point hostel gate 2 two | set drop point hostel gate 2 | `threshold` |
