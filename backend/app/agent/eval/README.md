# MealMate AI — ASR Post-Correction Evaluation Harness

## Metrics
- **Entity Recall / Precision / Entity WER**: Measures whether catalog entities (dishes, Campus Dabba items, drop points) are accurately recovered.
- **Overall WER (Safety Metric)**: Standard word error rate across the full utterance. Post-correction must **never** raise overall WER.
- **Translit-Aware WER**: Uses `indic-asr-bench` style consonant skeletons (ITRANS romanisation for Devanagari, folding `ph/f`, `w/v`, `z/j`, dropping vowels, ignoring skeletons `< 2` consonants) so Latin-script corrections against Devanagari references are scored fairly.
- **Edit Footprint**: Fraction of tokens modified from raw ASR output.
- **False-Correction Rate**: Fraction of `clean=true` utterances erroneously altered.

## Dataset (`asr_gold.jsonl`)
Contains `>= 300` utterances across:
- `dish`: Indian-English / Hinglish dish confusions (`which biryani`, `panini tikka`, etc.)
- `dabba_menu`: Campus Dabba weekly menu items (`rajma chawal`, `paneer bhurji`, `palak paneer`, etc.)
- `drop_point`: Campus delivery drop points (`hostel gate 2`, `academic block b`, etc.)
- `verb_ambiguity`: N-best dialogue-prior ties (`add` vs `had`, `remove` vs `remote`)
- `filler_split`: Word-boundary splits with filler words (`masala those are` -> `masala dosa`)
- `devanagari` / `mixed_script`: Hindi (`hi-IN`) & Marathi (`mr-IN`) Devanagari and code-mixed utterances
- `clean`: Utterances that must remain **unedited**

## Collecting Real Audio & Plugging in Public Benchmarks (Do Not Commit External Data)
1. **Real App Audio**: Record voice turns via the MealMate mic UI (`MediaRecorder` capture in Phase 5) or Indian-accent TTS (`en-IN`, `hi-IN`, `mr-IN`) and append `{asr_text, reference_text, alternatives, entities, slice}` rows to a local `local_recordings.jsonl`.
2. **Public Benchmarks** (keep outside git in `backend/app/agent/eval/external/`, gitignored):
   - **AI4Bharat Svarah** (Indian-accent English): Filter food/commerce subsets or run Web Speech / Whisper on Svarah audio and convert to `{asr_text, reference_text, slice: "svarah"}`.
   - **LAHAJA** (Hindi entities): Extract entity-rich utterances, map to `slice: "lahaja"`, score with `translit_aware=True`.
   - **IITG-HingCoS / HiACC** (Hinglish code-switched): Load code-mixed transcripts, pass through `evaluate_corrector(fn, rows=...)` without committing dataset files.

## Running
```powershell
cd backend
.\.venv\Scripts\python.exe -m app.agent.eval.runner
```
