# MealMate AI — Progress Tracker

_Last updated: 2026-11-30_

---

## Blueprint version gates

| Version | Scope | Gate | Status |
|---------|-------|------|--------|
| **V1** | Typed input, mock data, price engine | Totals match hand calculations | ✅ Done |
| **V2** | Voice in and out, confirmation | Full journey works; no order without explicit yes | ✅ Done |
| **V3** | Mixed language, noise, corrections, group orders | ≥95% key details correct at read-back | ⚠️ Built — gate not yet measured |
| **V4** | Four-week pilot, 100 users in Pune | 80% reach correct cart unaided; median <90 s; 40% return in week 4 | ❌ Not started |

---

## Build steps

| Step | Description | Status | Notes |
|------|-------------|--------|-------|
| 1 | Project setup, database, seed data | ✅ Done | Neon (Postgres 18); 8 restaurants, 40 dishes, 80 platform listings |
| 2 | Price engine and ranking, unit tests | ✅ Done | 36 unit tests; totals hand-verified in paise |
| 3 | Conversation agent and API | ✅ Done | LangGraph graph, rule-based + LLM intent, FastAPI endpoints |
| 4 | Frontend scaffold | ✅ Done | Next.js 16, all components, text input fully working |
| 5 | Voice input and output | ✅ Done | Browser Web Speech hooks + Sarvam drop-in hooks |
| 6 | Error cases and group ordering | ✅ Done | Platform-down, noise, cancel at every stage, group cart + fee split |
| 7 | README and 2-minute demo script | ❌ Not done | Needed before handoff to friend's frontend |

---

## What is built

### Backend (`backend/`)

| File | Purpose |
|------|---------|
| `app/main.py` | FastAPI entry point; registers all routers |
| `app/config.py` | Env-var settings via pydantic-settings |
| `app/db/models.py` | SQLAlchemy ORM: Restaurant, Dish, PlatformListing, ConversationSession, CartItem, DemoOrder |
| `app/db/session.py` | SQLAlchemy engine + `get_db` dependency; tuned for Neon (pool_pre_ping, SSL) |
| `app/seed/seed.py` | Idempotent seed: 8 restaurants, 40 dishes, 80 listings across Swiggy/Zomato |
| `app/pricing/engine.py` | `calculate_total`, `search_and_rank`, `calculate_group_order` — all arithmetic lives here |
| `app/agent/llm.py` | `extract_intent` — rule-based fallback + pluggable LLM (sarvam / openai / anthropic / gemini) |
| `app/agent/state.py` | `ConversationState` TypedDict — full serialisable session snapshot |
| `app/agent/nodes.py` | 12 node functions: search, add_to_cart, readback, confirm, cancel, greeting, allergy, unclear, group_start, group_collect, group_build_cart, ask_missing |
| `app/agent/graph.py` | `run_turn()` router — intent → node dispatch → state merge |
| `app/api/sessions.py` | `POST /sessions`, `GET /sessions/{id}`, `DELETE /sessions/{id}` |
| `app/api/chat.py` | `POST /chat` — main conversation turn; _noop_ sentinel for demo platform-down |
| `app/api/orders.py` | `GET /orders`, `GET /orders/{id}` |
| `app/api/sarvam.py` | `POST /sarvam/transcribe` (Saaras v4 STT), `POST /sarvam/speak` (Bulbul v4 Flash TTS) |
| `alembic/` | Migration `0001_initial_schema` — all 6 tables |
| `sarvam_first_call.py` | Standalone proof script for all three Sarvam API calls |

### Frontend (`frontend/src/`)

| File | Purpose |
|------|---------|
| `app/page.tsx` | Main page — session init, full state machine, all interactions wired |
| `app/layout.tsx` | Root layout with viewport meta for mobile |
| `components/MicButton.tsx` | 4-state button: idle / listening / thinking / speaking |
| `components/Transcript.tsx` | Chat bubbles + live interim transcript cursor |
| `components/ResultCards.tsx` | Up to 3 price-breakdown cards, tap to add |
| `components/Cart.tsx` | Cart summary with confirm button and mixed-platform warning |
| `components/ConfirmView.tsx` | Full order read-back with yes/cancel |
| `components/TextInput.tsx` | Text fallback input |
| `components/DemoControls.tsx` | Noise / low-confidence / platform-down / restore buttons |
| `components/OrderSuccess.tsx` | Post-order success screen |
| `hooks/useSpeechRecognition.ts` | Browser Web Speech API — 8s silence timer, interrupt, language switching |
| `hooks/useSpeechSynthesis.ts` | Browser TTS — emoji strip, voice fallback chain |
| `hooks/useSarvamSpeech.ts` | Drop-in Sarvam replacement — MediaRecorder → STT, fetch → TTS audio element |
| `lib/api.ts` | Typed fetch wrapper for all backend endpoints |
| `types/index.ts` | Shared TypeScript types |
| `types/speech.d.ts` | Web Speech API type declarations |

---

## Test results (last full run)

| Suite | File | Tests | Result |
|-------|------|-------|--------|
| Price engine unit tests | `app/pricing/test_engine.py` | 36 | ✅ 36/36 |
| Agent integration tests | `app/agent/test_agent.py` | 21 | ✅ 21/21 (requires Neon) |
| Step 6 tests | `app/agent/test_step6.py` | 20 | ✅ 20/20 (requires Neon) |
| **Total** | | **77** | **✅ 77/77** |

Non-DB tests (pricing + intent detection + LLM readiness) run in ~5s. DB tests take ~40s due to Neon round-trip latency from local dev to US-East-2.

---

## API endpoints

Base URL: `http://localhost:8000`  
Interactive docs: `http://localhost:8000/docs`

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Liveness check; returns `llm_provider` |
| POST | `/sessions` | Create conversation session |
| GET | `/sessions/{id}` | Get session status |
| DELETE | `/sessions/{id}` | Cancel session |
| POST | `/chat` | Main conversation turn |
| GET | `/orders` | List demo orders |
| GET | `/orders/{id}` | Get one demo order |
| POST | `/sarvam/transcribe` | STT — audio file → transcript (Saaras v4) |
| POST | `/sarvam/speak` | TTS — text → WAV audio (Bulbul v4 Flash) |

### `POST /chat` request shape
```json
{
  "session_id": "string",
  "message": "string",
  "simulate_platform_down": "swiggy | zomato | null"
}
```
Send `"message": "_noop_"` with `simulate_platform_down` to register a platform as down without sending a conversation turn.

---

## Spec rules implemented

| Rule | Where enforced |
|------|---------------|
| LLM extracts intent only; code does all arithmetic | `pricing/engine.py` owns all numbers; `agent/llm.py` returns no prices |
| Total = items + delivery + platform fee + packaging + tax − discount | `engine.py:calculate_total` |
| Ask for missing essentials one at a time | `graph.py` router; `nodes.py:node_ask_missing` |
| Quantity defaults to 1; agent says so | `state.py` default; `nodes.py` add-to-cart message |
| Never guess dish, quantity, or address | Rule-based: only matches known dish names; address requires explicit input or locality-fallback |
| Rank by total → delivery time → rating | `engine.py:search_and_rank` sort key |
| Show up to 3 within budget; if none, offer closest | `engine.py:search_and_rank` returns `(within[:3], over[:1])` |
| Backend rejects order without explicit cart read-back | `graph.py`: `pending_confirmation AND confirmation_read_back` both required |
| Any cart change cancels earlier confirmation | `nodes.py`: dish/quantity change sets both flags to False |
| Only "yes" / "haan order karo" / "हो ऑर्डर करा" confirm | `llm.py:_is_confirm` |
| "stop", "cancel", "ruko", "थांबा" cancel | `llm.py:_is_cancel` |
| If one platform fails, no overall cheapest claim | `nodes.py:_format_results` warns when `down_platforms` non-empty |
| Unclear speech: ask once, then show typing | `nodes.py:node_unclear` — count ≥ 2 triggers typing prompt |
| 8s silence: repeat once then pause | `useSpeechRecognition.ts` and `useSarvamSpeech.ts` silence timers |
| User interrupts: stop speaking, start listening | `page.tsx:handleMicPress` calls `synth.cancel()` then `speech.start()` |
| Allergy mentioned: disclaim, don't promise safety | `nodes.py:node_allergy_disclaimer` |
| Group orders: collect names, one cart, split fees equally | `nodes.py:node_start_group_order`, `engine.py:calculate_group_order` |

---

## Environment variables

| Variable | Required | Purpose |
|----------|----------|---------|
| `DATABASE_URL` | ✅ | Neon Postgres connection string (must include `?sslmode=require`) |
| `SARVAM_API_KEY` | ✅ for voice | Sarvam STT, TTS, and LLM |
| `LLM_PROVIDER` | — | `sarvam` / `openai` / `anthropic` / `gemini` / `none` (default: `none`) |
| `OPENAI_API_KEY` | if provider=openai | — |
| `ANTHROPIC_API_KEY` | if provider=anthropic | — |
| `GEMINI_API_KEY` | if provider=gemini | — |
| `BACKEND_PORT` | — | Default 8000 |
| `FRONTEND_PORT` | — | Default 3000 |
| `SECRET_KEY` | — | App secret; change before any public deploy |

---

## What the friend's frontend needs to know

1. **Run the backend first.** The frontend is stateless; every session and cart lives in the backend.
2. **All endpoints are at `NEXT_PUBLIC_API_URL`** (default `http://localhost:8000`). Set this in `frontend/.env.local`.
3. **Session lifecycle:** `POST /sessions` → get `session_id` → pass it in every `POST /chat` call → state is persisted server-side as JSON in `conversation_sessions.state_json`.
4. **Voice:** use `useSarvamSpeech` (hook in `src/hooks/`) for Sarvam-quality Indian-language voice, or `useSpeechRecognition` + `useSpeechSynthesis` for browser-native fallback. Both expose the same interface.
5. **Platform-down demo:** send `simulate_platform_down: "swiggy"` on any `/chat` call, or send `message: "_noop_"` with the flag to register it without a conversation turn.
6. **Confirmation gating:** the backend will never place an order unless `pending_confirmation` AND `confirmation_read_back` are both true. The frontend must let the user say/type "yes" after the read-back screen is shown.
7. **Money display:** all paise values in `state_snapshot` can be divided by 100 for INR. The `cart` array in the response already has `grand_total_rupees` as a float.

---

## Next steps (in order)

### Immediate
- [ ] **Step 7: README + 2-minute demo script** — setup instructions for new contributors; demo script covering happy path, platform-down, and group order

### V3 gate (before pilot)
- [ ] **Accuracy measurement** — run 20 test utterances across en-IN / hi-IN / mr-IN / mixed; record dish, quantity, and address accuracy at read-back; target ≥95%
- [ ] **Misheard phrase log** — add failures to `app/agent/test_agent.py` and re-run full suite
- [ ] **Mixed-language demo** — requires Sarvam LLM to be active (`LLM_PROVIDER=sarvam`); test "mujhe ek masala dosa chahiye at FC Road" end-to-end

### V4 pilot prerequisites
- [ ] Deploy backend to AWS EC2 (or Railway / Render) in a region close to Neon (US-East-2)
- [ ] Configure CORS for the production frontend domain
- [ ] Set up basic usage logging (session count, order count, language distribution)
- [ ] 2-minute onboarding screen for pilot users explaining the demo scope (no real orders)
