---
name: mealmate-voice-pipeline
description: Use when building or changing microphone input, speech recognition, text-to-speech, audio playback, voice fallbacks, or the Groq and Sarvam provider code in MealMate.
---

# Voice pipeline for MealMate

Voice is the product, but the app must still work with no keys, no mic and no internet voice service. A text box and tappable example prompts are ALWAYS visible next to the mic button.

## Speech to text (frontend first)

1. Use the browser Web Speech API (`window.SpeechRecognition || window.webkitSpeechRecognition`). Set `lang` from a language switcher: `mr-IN`, `hi-IN`, `en-IN`. Push-to-talk button, show interim results as a live transcript.
2. Handle `onerror` codes (`not-allowed`, `no-speech`, `network`, `audio-capture`) with a friendly message and the typed fallback. Chrome sends audio to an online service, so it needs internet.
3. If the browser has no support, or the user picks "better accuracy" and `/api/health` says Groq is configured, record with `MediaRecorder` and POST the audio to `/api/stt`. The backend forwards it to Groq's OpenAI-compatible transcription endpoint (`/openai/v1/audio/transcriptions`, model `whisper-large-v3-turbo`) and returns `{ text }`.
4. Never call Groq or Sarvam directly from the browser. Keys stay on the backend.

## Text to speech

Chain: Sarvam Bulbul (if `SARVAM_API_KEY` is set) -> browser `speechSynthesis`.

- Backend `POST /api/tts` with `{ text, language }` returns audio, or `204` when no key is set so the frontend uses `speechSynthesis`.
- Sarvam request parameters have changed between SDK versions. Read the current docs at https://docs.sarvam.ai/api/getting-started/models/bulbul before coding. Do not guess parameter names. Limit is 2,500 characters per request, so speak short replies only.
- Pick a Marathi or Hindi voice that matches the language switcher. Keep replies short, in native script, amounts spoken naturally, no emojis or markdown.
- Cache audio by hash of `(text, language)` in memory so repeated phrases cost nothing.
- For `speechSynthesis`, wait for `voiceschanged`, pick a voice whose `lang` starts with the target language, and fall back to the default voice.

## Offline mode notice

When a key is missing or a provider fails, show a small badge such as "Offline mode: browser voice". Never throw. Never block the typed flow.

## Cost guard

Per-IP rate limit on `/api/stt` and `/api/tts` (for example 30 requests per minute) so a demo cannot burn the free quota.

## Manual tests

- Chrome: speak a Marathi sentence, transcript appears, reply is spoken.
- Block the mic permission: typed flow still works.
- Remove all keys: app still answers typed requests, voice uses the browser.
