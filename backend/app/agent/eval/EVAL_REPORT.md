# ASR Corrector Evaluation, Ablations & Error Report

## Environment Availability
- `ai4bharat-transliteration` installed: `False` (falls back to rule-based transliterator when `False`)
- `GROQ_API_KEY` set: `False` (LLM_ASR_SELECT / WHISPER_NBEST fall back to deterministic when `False`)

## 1. Dev Split Flag Ablations (N=252)

| Config | Entity Recall | Entity Precision | Overall WER | Translit WER | Clean False-Edit | Edit Footprint | p95 Latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| `baseline (default)` | 0.9630 | 1.0000 | 0.0797 | 0.0368 | 0.0000 | 0.2076 | 5.129 ms |
| `+INDIC_XLIT` | 0.9630 | 1.0000 | 0.0797 | 0.0368 | 0.0000 | 0.2076 | 4.795 ms |
| `+LLM_ASR_SELECT` | 0.9630 | 1.0000 | 0.0797 | 0.0368 | 0.0000 | 0.2076 | 4.819 ms |
| `+WHISPER_NBEST` | 0.9630 | 1.0000 | 0.0797 | 0.0368 | 0.0000 | 0.2076 | 4.824 ms |
| `combined (all flags)` | 0.9630 | 1.0000 | 0.0797 | 0.0368 | 0.0000 | 0.2076 | 4.780 ms |

### Flag Defaults Recommendation
- `USE_INDIC_XLIT=0`: Off by default because `ai4bharat-transliteration` requires `fairseq` and adds heavy startup/inference latency while rule-based transliteration already achieves strong translit-aware recall.
- `USE_LLM_ASR_SELECT=0`: Off by default to guarantee `<15 ms` p95 latency and zero external API dependency; enable only when `GROQ_API_KEY` is configured and low-confidence ties occur.
- `USE_WHISPER_NBEST=0`: Off by default because multi-temperature Whisper decoding multiplies server-side ASR latency by 3x.

## 2. Dev vs. Frozen Held-Out Test Split (Zero Tuning on Test)

| Split | N | Raw WER | Overall WER | Translit WER | Entity Recall | Entity Precision | Clean False-Edit | p95 Latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `dev` | 252 | 0.1512 | 0.0797 | 0.0368 | 0.9630 | 1.0000 | 0.0000 | 5.129 ms |
| `test (frozen)` | 250 | 0.1609 | 0.0715 | 0.0294 | 0.9840 | 1.0000 | 0.0000 | 5.281 ms |
| **Gap (test - dev)** | — | +0.0097 | -0.0082 | -0.0074 | +0.0210 | +0.0000 | +0.0000 | — |

# Frozen Test Per-Slice Breakdown (Note: Translit WER is primary for Devanagari; Raw WER is diagnostic)

- **Utterances:** 250
- **Raw ASR WER:** 0.1609
- **Post-Correction Overall WER:** 0.0715
- **Translit-Aware WER:** 0.0294
- **Entity WER:** 0.0200
- **Entity Recall:** 0.9840
- **Entity Precision:** 1.0000
- **Edit Footprint:** 0.2198
- **False-Correction Rate (Clean):** 0.0000
- **Latency (p50 / p95):** 1.376 ms / 5.281 ms

## Per-Slice Breakdown

| Slice | N | Raw WER | WER | Translit WER | Entity Recall | False-Edit Rate |
|---|---:|---:|---:|---:|---:|---:|
| `clean` | 105 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.0000 |
| `dabba_menu` | 22 | 0.2435 | 0.0696 | 0.0696 | 1.0000 | — |
| `devanagari` | 22 | 0.0000 | 0.7797 | 0.1356 | 0.9545 | — |
| `dish` | 30 | 0.3226 | 0.0645 | 0.0430 | 0.9333 | — |
| `drop_point` | 18 | 0.1957 | 0.0870 | 0.0870 | 1.0000 | — |
| `filler_split` | 18 | 0.5000 | 0.0000 | 0.0000 | 1.0000 | — |
| `mixed_script` | 15 | 0.5238 | 0.0000 | 0.0000 | 1.0000 | — |
| `verb_ambiguity` | 20 | 0.3125 | 0.0000 | 0.0000 | 1.0000 | — |

## 3. 20 Worst Remaining Failures on Dev Split

| # | ID | Slice | Heard Text | Chosen Output | Expected Text | Likely Cause |
|---:|---|---|---|---|---|---|
| 1 | `utt_0019` | `dish` | search panir butter masala | search panir butter naan masala chai | search paneer butter masala | `missing_alias` |
| 2 | `utt_0182` | `filler_split` | masala those are | masala chai those are | masala dosa | `threshold` |
| 3 | `utt_0194` | `filler_split` | order masala those are | order masala chai those are | order masala dosa | `threshold` |
| 4 | `utt_0206` | `filler_split` | want masala those are | want masala chai those are | want masala dosa | `threshold` |
| 5 | `utt_0232` | `devanagari` | पनीर बटर मसाला दाखवा | paneer bhurji masala chai दाखवा | पनीर बटर मसाला दाखवा | `transliteration_rule` |
| 6 | `utt_0262` | `devanagari` | पनीर बटर मसाला दाखवा | paneer bhurji masala chai दाखवा | पनीर बटर मसाला दाखवा | `transliteration_rule` |
| 7 | `utt_0025` | `dish` | get me masala those | get me masala chai those | get me masala dosa | `missing_alias` |
| 8 | `utt_0065` | `dabba_menu` | is alu gobi in todays menu | aloo gobhi in todays menu | is aloo gobhi in todays menu | `missing_alias` |
| 9 | `utt_0077` | `dabba_menu` | is mung dal khichadi in todays menu | moong dal khichdi in todays menu | is moong dal khichdi in todays menu | `missing_alias` |
| 10 | `utt_0083` | `dabba_menu` | is channa masala in todays menu | chana masala in todays menu | is chana masala in todays menu | `missing_alias` |
| 11 | `utt_0089` | `dabba_menu` | is dal tadaka in todays menu | dal tadka in todays menu | is dal tadka in todays menu | `missing_alias` |
| 12 | `utt_0095` | `dabba_menu` | is kadai panir in todays menu | kadai paneer in todays menu | is kadai paneer in todays menu | `missing_alias` |
| 13 | `utt_0101` | `dabba_menu` | is moong daal khichdi in todays menu | moong dal khichdi in todays menu | is moong dal khichdi in todays menu | `missing_alias` |
| 14 | `utt_0218` | `devanagari` | व्हेज बिर्याणी | veg biryani | व्हेज बिर्याणी | `transliteration_rule` |
| 15 | `utt_0228` | `devanagari` | मला व्हेज बिर्याणी हवी आहे | मला veg biryani हवी आहे | मला व्हेज बिर्याणी हवी आहे | `transliteration_rule` |
| 16 | `utt_0238` | `devanagari` | हक्का नूडल्स | hakka noodles | हक्का नूडल्स | `transliteration_rule` |
| 17 | `utt_0242` | `devanagari` | आलू पराठा | aloo paratha | आलू पराठा | `transliteration_rule` |
| 18 | `utt_0248` | `devanagari` | व्हेज बिर्याणी | veg biryani | व्हेज बिर्याणी | `transliteration_rule` |
| 19 | `utt_0258` | `devanagari` | मला व्हेज बिर्याणी हवी आहे | मला veg biryani हवी आहे | मला व्हेज बिर्याणी हवी आहे | `transliteration_rule` |
| 20 | `utt_0049` | `dish` | search bundi raita | search bundi raita | search boondi raita | `threshold` |
