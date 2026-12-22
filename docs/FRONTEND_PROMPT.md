# MealMate frontend build prompt

This file REPLACES any earlier burger / "BUN HOUSE" landing-page prompt. Ignore that one. We are building MealMate, a voice-first food ordering assistant, not a restaurant website.

Read `AGENTS.md` first and obey its hard constraints (keyless start, Docker, port 3000, simulated data). Use the skills `mealmate-voice-pipeline` and `mealmate-intent-parser` for the voice and chat contract.

## Goal

A premium, editorial single-page app. It keeps the visual direction of the reference (terracotta and cream, high-contrast serif headlines, small spaced sans labels, cinematic restrained motion) but every section serves the product: the user speaks or types a food request, sees ranked options with FINAL prices on simulated Swiggy and Zomato, edits a cart, and confirms a demo order.

The working ordering flow matters more than the animation. Build in this priority order:

1. [MUST] Section 3 "The Table" (the working app) and the API layer
2. [MUST] Section 1 "The Ask" (hero with mic and text input)
3. [MUST] Header, mobile menu, language switcher, offline badge
4. [SHOULD] Section 2 "How it works" with scroll-driven motion
5. [SHOULD] Side section indicator, dots, progress line
6. [STRETCH] Anything else (GSAP, extra polish). Do not add GSAP or Framer Motion unless everything above is done and tested.

## Brand

- Wordmark top-left: large serif "Meal" followed by italic "mate", with a small italic subtitle "voice food assistant".
- Cream or white on terracotta, dark brown or charcoal on cream.
- Palette as CSS variables: terracotta `#B85116`, cream `#F5F0DF`, charcoal `#171411`, chocolate `#321A12`, butter `#E9B949`, tomato `#B8412D`, lettuce `#5D7D45`, white `#FFFFFF`.
- Fonts bundled at build time with `@fontsource/playfair-display` (headlines, uppercase, tight line-height) and `@fontsource/inter` (UI, labels, uppercase with letter spacing). No CDN, no Google Fonts link: the app must look right offline.
- Also CSS variables for spacing, radius, motion timing.

## Layout: single page, three sections

### 01 THE ASK (terracotta, full viewport)

- Label "01. THE ASK". Headline "SAY WHAT YOU'RE HUNGRY FOR." Supporting line "Speak in Marathi, Hindi or English. We compare the final price and prepare your order."
- Input module: large round push-to-talk mic button with a soft pulse ring while listening, a live transcript line, a text input with a Send button, and a language switcher (मराठी / हिन्दी / English).
- Four tappable example chips that change with the selected language, for example:
  - `मला २०० रुपयांच्या आत व्हेज बिर्याणी हवी आहे`
  - `मुझे 150 के अंदर पनीर चाहिए`
  - `Veg biryani under ₹200`
  - `Dinner for two, vegetarian, under ₹400`
- Right side visual, art-directed with SVG and CSS only (no photos, no emoji, no crude drawings): a large cream plate circle with a floating receipt-style price comparison card showing two rows, "Swiggy ₹190" and "Zomato ₹175 · cheapest", labelled "DEMO". Very subtle float animation, staggered fade-up on the text.
- Submitting a request (mic, Send or chip) smooth-scrolls to Section 3 and starts the conversation.

### 02 HOW IT WORKS (cream)

- Label "02. HOW IT WORKS". Headline "FOUR STEPS. ONE CONVERSATION."
- Four editorial cards in a vertical or slightly diagonal stack: SPEAK, UNDERSTAND, COMPARE, CONFIRM, each with one short line of copy and a simple SVG icon.
- Scroll-driven motion: cards start close together and separate with slightly different parallax speeds as the section scrolls, with thin leader lines and small labels fading in. Use plain CSS transforms driven by a small scroll hook (`requestAnimationFrame`, passive listener). Keep it controlled and inside the viewport.
- On mobile and with `prefers-reduced-motion`, show a clean static stack or grid.

### 03 THE TABLE (cream, the working app)

- Label "03. THE TABLE". Headline "YOUR ORDER, YOUR WAY."
- Desktop two columns, mobile single column:
  - Left: conversation. Minimal editorial message styling, assistant replies are also spoken, typing indicator, the input and mic fixed at the bottom of the panel.
  - Right: options and cart.
- Options (up to 3 cards): restaurant, dish, platform tag, ETA, large final price in serif, a collapsible breakdown (food, delivery, platform fee, packaging, tax, discount), a "CHEAPEST" badge, "saves ₹X vs other platform", a clear "SIMULATED" tag, and a SELECT button.
- Cart: items with quantity stepper and remove, running totals from the server, address chip (Hostel / Home / Office) shown when the assistant asks, and a "PLACE DEMO ORDER" button.
- Confirmation modal reads back restaurant, items and quantities, platform, address and final amount, with Confirm and Cancel. Success state shows the demo order number and the line "No real order or payment takes place."
- Mobile: cart becomes a bottom sheet; all tap targets at least 44px.

## Fixed UI

- Header, transparent, adapts text colour to the section behind it. Left: logo. Center (desktop): HOME, HOW IT WORKS, ORDER. Right: language switcher, a pill button "START ORDER" (scrolls to Section 3 and focuses the input), hamburger on mobile.
- Mobile menu overlay with slide or fade, close button, focus trap, Escape closes, page scroll locked while open, clicking an item closes it and smooth-scrolls.
- [SHOULD] Left rotated indicator "SECTION 01 / THE ASK" that updates on scroll. Right three circular dots (active filled, clickable). Thin bottom progress line (white on terracotta, dark on cream).
- Small badge near the header: "AI mode" or "Offline mode: browser voice", based on `/api/health` and the `mode` field in chat responses.
- Footer: "All restaurants, dishes and prices are simulated. Not real Swiggy or Zomato data."

## Voice behaviour (frontend)

- Web Speech API with `lang` from the switcher (`mr-IN`, `hi-IN`, `en-IN`), push-to-talk, interim results in the live transcript.
- Handle `not-allowed`, `no-speech`, `network`, `audio-capture` and missing support with a friendly message. The typed flow always works.
- Speak assistant replies with `speechSynthesis` (pick a voice matching the language), or play audio from `POST /api/tts` when it returns audio (204 means use `speechSynthesis`). Provide a mute toggle.
- Never call Groq or Sarvam from the browser.

## API layer

Create `src/types.ts` and `src/api.ts` with typed functions. Document every endpoint shape you assume in `docs/API_CONTRACT.md` so the backend can match it.

- `GET /api/health` -> `{ ok, keys: { groq, sarvam } }`
- `POST /api/chat` `{ message, language, sessionId }` -> `{ reply, intent, options?, cart?, needsConfirm?, orderId?, mode }`
- `POST /api/cart` `{ sessionId, action: "select" | "add" | "remove" | "setQty" | "setAddress", ... }` -> `{ cart }`
- `POST /api/order` `{ sessionId, confirm: true }` -> `{ orderId, summary }`
- `POST /api/tts` `{ text, language }` -> audio or 204

Option shape: `{ id, restaurant, dish, platform: "swiggy" | "zomato", etaMin, breakdown: { subtotal, delivery, platformFee, packaging, tax, discount, total }, cheapest, savesVsOther? }`.

Add `src/mocks.ts` used ONLY when `VITE_USE_MOCK=true` in dev, so the UI can be built before the backend is ready. The Docker build must use the real API.

## Language

`src/i18n.ts` with English, Hindi and Marathi strings for all UI chrome (labels, buttons, notices, error messages). Persist the language choice in memory only (no cookies needed).

## Technical rules

- React + TypeScript + Vite. Tailwind CSS or clean modular CSS with the variables above. Only add dependencies that are free and open source; keep the list short (react, react-dom, tailwind, `@fontsource/*`).
- Semantic HTML, reusable components, for example: Header, MobileMenu, SectionIndicator, ScrollProgress, HeroSection, HowItWorksSection, TableSection, Conversation, OptionCard, Cart, ConfirmModal, LanguageSwitcher, StatusBadge, Button, Footer.
- No external image URLs and no CDN assets. Visuals are SVG and CSS. Keep a `public/images/` folder for assets we may add later, with alt text and fixed dimensions to avoid layout shift.
- Accessibility: visible focus styles, keyboard-accessible menu and modal, `aria-live` for assistant replies, sufficient contrast, no tiny text.
- `prefers-reduced-motion`: disable or simplify all parallax and pulsing.
- No horizontal overflow, no broken links, no console errors, no lorem ipsum.

## Avoid

Generic restaurant templates, bright fast-food colours, heavy shadows, busy gradients, cartoon art, uncontrolled parallax, non-functional buttons, anything that breaks the keyless Docker start.

## Done means

1. `cd frontend && npm run build` passes and `docker compose up --build` still opens the app on http://localhost:3000 with no `.env`.
2. With the real backend (or mocks in dev) this works end to end: tap a chip, see ranked options, select one, answer the address question, place the demo order, see the order number.
3. Desktop, tablet and mobile layouts checked; mobile menu, Escape, scroll lock and section navigation work; reduced-motion checked; no overflow or console errors.
4. Commit small and often.
