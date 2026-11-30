"""
Sarvam AI — three first calls, one per API.

Run from the backend/ directory:
    python sarvam_first_call.py

Outputs
  tts_output.wav  — Bulbul TTS audio
  Prints STT transcript and chat reply to stdout.
"""

import os, base64, pathlib, textwrap
from sarvamai import SarvamAI
from sarvamai.play import save

key = os.environ.get("SARVAM_API_KEY", "")
if not key:
    raise SystemExit("SARVAM_API_KEY not set. Add it to .env and re-run.")

client = SarvamAI(api_subscription_key=key)

# ── 1. Text-to-Speech (Bulbul v4 Flash) ───────────────────────────────────────
print("── TTS ──────────────────────────────────────────────────────────")
tts_resp = client.text_to_speech.convert(
    text="Namaste! MealMate AI mein aapka swagat hai. Aap kya order karna chahenge?",
    language_code="hi-IN",
    model="bulbul:v4-flash",
    speaker="ritu_hi_customer",
)
out_path = pathlib.Path("tts_output.wav")
save(tts_resp, str(out_path))
print(f"Saved {out_path} ({out_path.stat().st_size:,} bytes)")

# ── 2. Speech-to-Text (Saaras v4) ─────────────────────────────────────────────
# Re-use the wav we just generated so we need no external audio file.
print("\n── STT ──────────────────────────────────────────────────────────")
with open(out_path, "rb") as f:
    stt_resp = client.speech_to_text.transcribe(
        file=f,
        model="saaras:v4",
        mode="transcribe",
        language_code="hi-IN",
    )
print(f"Transcript : {stt_resp.transcript!r}")
print(f"Language   : {stt_resp.language_code}  (confidence {getattr(stt_resp, 'language_probability', 'n/a')})")

# ── 3. Chat (sarvam-105b) ─────────────────────────────────────────────────────
print("\n── Chat ─────────────────────────────────────────────────────────")
from openai import OpenAI          # Sarvam Token Factory is OpenAI-compatible

chat_client = OpenAI(
    api_key=key,
    base_url="https://api.sarvam.ai/v2",
)
chat_resp = chat_client.chat.completions.create(
    model="sarvam-105b-conversations",
    messages=[
        {
            "role": "system",
            "content": (
                "You are MealMate AI, a food ordering assistant for Indian users. "
                "Reply in the same language the user writes in. Keep replies short."
            ),
        },
        {"role": "user", "content": "Mujhe ek masala dosa aur ek filter coffee chahiye."},
    ],
    max_tokens=200,
)
reply = chat_resp.choices[0].message.content
print("User  : Mujhe ek masala dosa aur ek filter coffee chahiye.")
print(f"Agent : {reply}")
print("\n✅  All three Sarvam API calls succeeded.")
