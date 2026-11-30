# MealMate AI
### Pitch Deck — Round 2 Submission · November 2026

---

## 1. Problem and Solution

### The problem

Food delivery in India is a \$8 billion market, yet ordering remains a friction-heavy, screen-first experience that excludes a large share of the population.

**Who has the problem:**

- **Semi-literate and first-time smartphone users** — roughly 300 million Indians who can speak fluently but struggle with English menus, small text, and multi-step checkout flows.
- **Busy, hands-free users** — people cooking, driving, or caring for children who cannot spare both hands and eyes for a 10-step ordering flow.
- **Multilingual urban households** — families in cities like Pune, Mumbai, and Hyderabad who naturally mix Hindi, Marathi, and English in a single sentence and are poorly served by apps that expect one language at a time.
- **Price-sensitive comparison shoppers** — users who want to know whether the same dish is cheaper on Swiggy or Zomato but must open two apps, navigate both menus, and do the arithmetic themselves.

The core pain is a gap between how people naturally talk about food ("ek masala dosa, Zomato se sasta wala, FC Road pe deliver karo") and what current apps require: taps, scrolls, and typed searches across separate platforms in a single chosen language.

### The solution

MealMate AI is a voice-first food ordering assistant that takes one spoken request — in English, Hindi, Marathi, or any mix — compares prices across platforms, and confirms the order with a full spoken read-back before anything is placed.

**How it works, step by step:**

1. The user taps the microphone and speaks naturally: dish, budget, any preferences, delivery address.
2. The agent asks for any missing essentials (dish, quantity, address) one question at a time — it never guesses.
3. MealMate searches both Swiggy and Zomato simultaneously, prices every option to the rupee (items + delivery + platform fee + packaging + tax − discount), and ranks by final total, then delivery speed, then rating.
4. It presents up to three options as spoken summaries and tappable cards.
5. The user picks by voice ("second one") or tap.
6. The agent reads back the complete order — items, quantities, platform, address, final price — and waits for an explicit "yes" or "haan order karo" before confirming. It will never place an order without that confirmation.
7. The user can say "cancel" or "ruko" at any point to stop.

**What makes this different from tapping the mic in Swiggy or Zomato:**
- Cross-platform comparison in a single conversation.
- All arithmetic is done by code, not by the language model, so prices are never hallucinated.
- Designed from the start for Indian multilingual input (en-IN, hi-IN, mr-IN and code-switched combinations).
- One screen. No navigation. No menus to scroll.

---

## 2. Who It Is For

### Primary users

**Urban and peri-urban Indian food delivery customers aged 18–45** who:
- Order food at least twice a week.
- Are on Android or iOS with a mid-range smartphone.
- Naturally code-switch between English and at least one Indian language.
- Are at least occasionally hands-free (commuting, cooking, at a desk).

### Secondary users

**Price-conscious students and young professionals** (18–28) in Tier 1 and Tier 2 cities who run separate checks on Swiggy and Zomato before ordering and would save significant time if that comparison happened automatically.

### Market size

| Segment | Estimate | Source basis |
|---|---|---|
| Active food delivery users in India (2026) | ~110 million | IAMAI / Redseer estimates |
| Users in English + at least one Indian language | ~60 million | Census + urban literacy data |
| Hands-free or accessibility-motivated orderers | ~15 million | Rough estimate: 25% of bilingual urban segment |
| Realistic pilot-stage addressable market (Pune, Mumbai, Hyderabad) | ~3 million | City-level delivery-active user estimates |

The V4 pilot targets 100 users in Pune. Even at 1% conversion of the realistic addressable market in just those three cities, the product reaches 30,000 users without any paid marketing. That is enough to validate retention and unit economics before expanding.

---

## 3. What It Depends On

### Voice layer

| Component | Current choice | What we use it for |
|---|---|---|
| Speech-to-text (STT) | Browser Web Speech API (default) + Sarvam Saaras v4 (drop-in) | Converts spoken audio to text |
| Text-to-speech (TTS) | Browser Speech Synthesis (default) + Sarvam Bulbul v4 Flash (drop-in) | Reads agent replies aloud |

**Risk — Sarvam pricing or availability changes:**
Sarvam is the best available Indian-language STT/TTS today, but the browser fallback (Web Speech API on Chrome/Edge, Speech Synthesis everywhere) already works end-to-end for English and reasonably well for Hindi. The two STT/TTS hooks share the same interface, so swapping them requires changing one environment variable (`STT_PROVIDER`, `TTS_PROVIDER`), not rewriting the app. Alternative providers include OpenAI Whisper (STT), Google Cloud Speech-to-Text (multilingual, strong Hindi), Azure Cognitive Services, and ElevenLabs (TTS). None of these are single points of failure because the browser APIs provide a free, zero-dependency floor.

### Language model

| Component | Current choice | Purpose |
|---|---|---|
| Intent extraction | Rule-based fallback (default) + pluggable LLM | Parses dish, quantity, address, budget, language from raw text |
| Pluggable providers | Sarvam LLM, OpenAI GPT-4o, Anthropic Claude, Google Gemini | Any one can be set via `LLM_PROVIDER` env var |

**Risk — LLM costs rise or a provider shuts down:**
The LLM is used only for intent extraction — a narrow, structured task. The rule-based fallback handles the common case (English and simple Hindi) with zero API cost. The agent never delegates arithmetic to the model; all pricing runs in `pricing/engine.py` in Python. This means: (a) a hallucinated price is architecturally impossible, and (b) the app continues to work without any LLM key set, with only a marginal drop in accuracy on complex mixed-language input. Switching providers is a one-line config change. We have tested with four providers; no single vendor lock-in exists.

### Platform data

| Component | Current choice | Dependency |
|---|---|---|
| Restaurant and menu data | Mock Postgres DB (8 restaurants, 40 dishes, 80 listings) | Demo only; no real API calls |
| Platform adapters | `PlatformAdapter` interface in `pricing/engine.py` | Isolates mock data from ordering logic |

**Risk — Swiggy or Zomato do not grant API access:**
The current build uses mock data precisely to demonstrate the product without needing production API access. The platform adapter layer means real data can replace mock data by implementing the adapter interface, with no changes to the agent, pricing engine, or frontend. For the pilot, we plan to apply for Swiggy MCP access (Builders Club programme, which exposes 20 Food tools over a standard MCP server) and explore the Zomato partner programme. If neither grants access in time, the pilot runs on extended mock data that more accurately reflects real Pune restaurant pricing.

### Infrastructure

| Component | Choice | Monthly cost estimate |
|---|---|---|
| Database | Neon Postgres (serverless) | \$0 on free tier for pilot |
| Backend hosting | AWS EC2 t3.small (or Railway / Render) | ~\$15–20/month |
| Frontend hosting | Vercel (Next.js native) | \$0 on hobby tier |

**Risk — costs scale with users:**
At 100 pilot users making ~5 orders/week each, the backend handles ~500 requests/week, well within free or near-free tiers. At 10,000 users, monthly infrastructure cost is estimated at under \$200 — covered by even a minimal monetisation plan (see Section 4). The only expensive component at scale is the LLM API; the rule-based fallback eliminates this cost for the majority of requests.

---

## 4. Launch Plan

### Phase 1 — Private pilot (December 2026 – January 2027): 100 users in Pune

**Goal:** Validate the V4 success metrics — 80% of users reach a correct cart without typing; median journey under 90 seconds; 40% return in week four.

**How we reach the first 100 users:**
- Personal network: Parth's college classmates and colleagues in Pune. Target: 30 users in week one, zero marketing spend.
- WhatsApp group seeding: share a 30-second screen recording showing the voice ordering flow. The wow-moment (cross-platform comparison by voice) is immediately shareable.
- Campus placement at two Pune engineering colleges (COEP, VIT Pune) via student tech communities. Target: 40 more users.
- Remaining 30 through one local foodie WhatsApp group and one tech Twitter/X thread showing the demo video.

**Onboarding:** A 2-minute in-app screen explains the demo scope (no real orders placed). Users are asked to try the happy path, the platform-down scenario, and one group order.

**Measurement:** Server-side session logs capture: time from first word to confirmed cart, number of correction turns, language distribution, and whether the user returned within 7 days.

### Phase 2 — Closed beta (February – March 2027): 1,000 users in Pune and Mumbai

**Goal:** Confirm the product works in production conditions with real Swiggy data (pending MCP access) and iterate on the most common failure modes found in Phase 1.

**Channels:**
- Referral: each Phase 1 user gets 3 invite codes for friends. Activated by a simple "you've been invited" WhatsApp message with a link.
- Press: one blog post on a tech publication (The Ken, YourStory, or Entrackr) framing the story as "voice ordering for Bharat." Cost: \$0 if earned media.
- Student ambassador at 5 Pune and Mumbai colleges: 1 student per campus, compensated with a small stipend or early access credits.

### Phase 3 — Public launch (Q2 2027): 10,000+ users, Pune / Mumbai / Hyderabad

**Goal:** Prove retention, measure LTV, and begin the conversation with Swiggy or Zomato about a partnership or acquisition.

**Channels:**
- App stores (PWA-first, then native wrappers if needed).
- Performance marketing on Instagram Reels targeting 18–30 urban Indians who follow food content — the cross-platform price comparison is a scroll-stopping demo.
- Partnership with Swiggy Builders Club: MealMate is a natural showcase for the Swiggy MCP ecosystem, which gives us co-marketing leverage at no direct cost.

**Monetisation options (not yet decided):**
- Affiliate / referral fees from Swiggy and Zomato per order placed through MealMate.
- Swiggy One or Zomato Gold bundle partnership.
- Freemium: basic voice ordering free, advanced features (saved preferences, group order history, budget nudges) on a \$1/month subscription.

### Success metric timeline

| Milestone | Date | Metric |
|---|---|---|
| V4 pilot starts | 1 Dec 2026 | 100 users onboarded |
| V4 gate measured | 31 Jan 2027 | 80% correct cart, median \<90 s, 40% week-4 return |
| Real Swiggy data live | 28 Feb 2027 | Pending MCP access approval |
| Closed beta ends | 31 Mar 2027 | 1,000 users, NPS \>50 |
| Public launch | 30 Jun 2027 | 10,000 MAU |

---

## Summary

MealMate AI solves a real, daily friction for 60+ million bilingual Indian smartphone users: ordering food across two platforms by speaking naturally, in any language, without touching a menu. The prototype is built, tested (77/77 tests passing), and ready to pilot. The tech stack has no single point of failure — every critical component has a free or cheap alternative. The launch plan starts with 100 real users in Pune this month and scales on referral and earned media before any paid spend.

**GitHub:** github.com/7parth/mealMate
