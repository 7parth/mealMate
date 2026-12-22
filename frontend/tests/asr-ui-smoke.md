# ASR UI Smoke-Test Checklist

Run against `http://localhost:5173/assistant` (dev) or `http://localhost:3000/assistant`:

1. **Optimistic User Bubble**
   - Open the AI Assistant modal and type or speak `"Which Biryani under 200"`.
   - **Expected**: The modal immediately docks to the bottom-right corner (`food_order` + Simulated mode) and the user bubble/caption optimistically shows `"Which Biryani under 200"` while the backend request is in flight.

2. **Corrected Text + `"heard: <original>"` Affordance**
   - Wait for `POST /api/chat` to respond with `original_text: "Which Biryani under 200"`, `corrected_text: "veg biryani under 200"`, `edits: [{from: "Which Biryani", to: "veg biryani", source: "dish", score: ...}]`.
   - **Expected**: Re-open the AI bubble; the latest user pill now displays `“veg biryani under 200”` with a subtle sub-line `heard: “Which Biryani under 200”` and an `Undo` button.

3. **One-Tap `Undo` Resubmits Original**
   - Click `Undo` next to `heard: “Which Biryani under 200”`.
   - **Expected**: `POST /api/chat` is sent with `message: "Which Biryani under 200"` and `skip_asr_correction: true`, so the backend does not re-apply the correction.

4. **Low-Confidence `MediaRecorder` Fallback**
   - Enable the mic (`handleMicPress`) and speak an utterance where Chrome `SpeechRecognition` reports `confidence < 0.60` (or mock `lastRes[0].confidence = 0.42` in DevTools).
   - **Expected**: `stopMediaRecorder()` produces a `.webm` `Blob` and calls `POST /api/asr/transcribe` before `submitMessage`. When `GROQ_API_KEY` / `SARVAM_API_KEY` is unset (`503`), it silently falls back to the Web Speech transcript without crashing.

5. **Dev-Only Record & Log Mode**
   - Open `Settings ⚙` inside the AI modal -> toggle **Dev: Record & Log Audio** to `Recording ON`, enter a Speaker ID and noise condition, and speak an utterance.
   - **Expected**: `POST /api/asr/log` saves `.webm` + JSONL metadata into gitignored `backend/app/agent/eval/local_recordings/`.
