# Real-Audio Collection Checklist

Target before tuning on real voice data:
- [ ] **>= 300 utterances** total across all conditions
- [ ] **>= 5 distinct speakers** (varied regional accents)
- [ ] **Languages**: `en-IN`, `hi-IN`, `mr-IN` (including code-mixed Hinglish & Marathlish)
- [ ] **Acoustic conditions**:
  - [ ] Quiet room (close mic)
  - [ ] Noisy room / background chatter / fan
  - [ ] Speakerphone / far-field mic
- [ ] **Unseen entities**: Dish names and drop-point names never used in the synthetic gold set
- [ ] **Clean utterances**: Conversational / non-entity queries where NO edit should occur
- [ ] **Speaker-disjoint split**: Freeze the `test` speaker set; never tune thresholds or aliases on `test`

## Workflow
1. Open Assistant -> Settings -> enable **Dev: Record & Log Audio** (consent notice shown; stored locally in gitignored `backend/app/agent/eval/local_recordings/`).
2. Speak utterances across speakers/locales/environments.
3. Label ground-truth transcripts quickly via:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m app.agent.eval.label_recordings
   ```
4. Split into speaker-disjoint `dev` and frozen `test` sets:
   ```powershell
   .\.venv\Scripts\python.exe -m app.agent.eval.label_recordings --split
   ```
