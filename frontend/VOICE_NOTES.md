# Voice Input / Output — Notes and Limitations

## Speech Recognition (input)

| Browser | en-IN | hi-IN | mr-IN | Mixed |
|---------|-------|-------|-------|-------|
| Chrome desktop (macOS/Windows) | ✅ | ✅* | ⚠️† | ⚠️ |
| Chrome Android | ✅ | ✅ | ✅ | ✅ best |
| Safari macOS 17+ | ✅ | ⚠️ | ❌ | ❌ |
| Firefox | ❌ | ❌ | ❌ | ❌ |
| Edge (Chromium) | ✅ | ✅* | ⚠️ | ⚠️ |

\* Requires the language pack installed in the OS  
† Marathi recognition quality varies; Chrome may fall back to Hindi phonemes

### One locale per session
The Web Speech API accepts one `lang` value per `SpeechRecognition` instance.
Switching locale requires stopping and restarting. The language dropdown does
this automatically but recognition won't resume until the user taps the mic again.

### Mixed-language input
Sentences like "mujhe ek masala dosa chahiye at FC Road" work best on Android
Chrome with `hi-IN` selected. The rule-based fallback understands dish names in
any script. For full Hinglish/Marathlish support, add a real LLM provider
(Step 6 prerequisite for mixed-language demo).

### Silence timer
8 seconds of silence fires `onSilence`. The last assistant message is repeated
once; after a second consecutive silence the mic pauses and the cart is kept.

### Interrupts
Pressing the mic button while the assistant is speaking cancels TTS immediately
and starts listening. The in-progress sentence is discarded.

### After 2 recognition failures
The text input becomes visible and a spoken prompt asks the user to type.

## Speech Synthesis (output)

| OS | en-IN | hi-IN | mr-IN |
|----|-------|-------|-------|
| macOS 14+ | ✅ Rishi / Lekha | ✅ Lekha | ⚠️ falls back |
| iOS 17+ | ✅ | ✅ | ⚠️ |
| Android Chrome | ✅ | ✅ | ✅ |
| Windows 11 | ✅ | ✅* | ❌ |

\* Requires Hindi language pack in Windows Settings → Time & language

### Emoji and markdown
Stripped automatically before synthesis to avoid "sparkles", "asterisk", etc.
₹ amounts are spoken as "X rupees".
