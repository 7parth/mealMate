# MealMate landing page: scroll-driven ingredient animation

This REPLACES the burger / BUN HOUSE landing prompt. Do not copy any restaurant name, logo, copy or imagery from the reference video. Recreate only its motion language, with a MealMate burger.

Read AGENTS.md first (keyless Docker start, port 3000, simulated data labelled, no CDN). The landing page lives at `/`. Its CTAs open the working app at `/assistant` (built per FRONTEND_PROMPT.md). Build `/assistant` FIRST; this landing page comes second.

## What the reference does (3 sections, one pinned burger)

1. Terracotta hero: dish large on the right, huge serif headline on the left, small CTA pill. Subtle float.
2. Scroll down: background turns cream, the dish breaks apart into its ingredients that drift and rotate in a controlled exploded view. Thin leader lines point from each ingredient to small italic serif labels. Section title moves to the top-left.
3. Ingredients fall back together into a finished plated dish, centered, with the headline above and an outlined pill button below.
4. Scrolling back up reverses it. It is one continuous sequence, never a reset.

Fixed UI: logo top-left, centered nav, outlined pill + hamburger top-right, rotated "SECTION 01" with a thin vertical line on the left, three dots on the right (active filled), thin segmented progress line at the bottom.

## MealMate version

Dish: **a premium burger**. Layers, top to bottom: sesame brioche top bun, signature sauce, lettuce, tomato slices, pickles, caramelized onions, melted cheddar, two smashed patties, bottom bun. Each is its own element.

### Section 01, terracotta (#B85116)
- Small label: `01 · THE ASK`
- Headline (serif, uppercase, tight): `SAY WHAT YOU'RE HUNGRY FOR.`
- Copy: `Speak in Marathi, Hindi or English. We compare the final price and prepare your order.`
- CTA cream pill: `ASK MEALMATE →` goes to `/assistant`
- Right: the assembled burger, soft glow, very slow float.

### Section 02, cream (#F5F0DF)
- Label: `02 · THE UNDERSTANDING`. Headline top-left: `EVERY CRAVING HAS A CONTEXT.`
- The burger separates vertically into its layers, each with a different distance, small x offset and rotation. Italic serif labels with leader lines and dots. Each label maps an ingredient to what MealMate understands:
  - Top bun → `Language: मराठी · हिन्दी · English`
  - Sauce → `Spice: medium`
  - Lettuce → `Diet: veg or non-veg`
  - Tomato → `Dish: burger`
  - Pickles → `People: two`
  - Onions → `Budget: under ₹200`
  - Cheese → `Platform: Swiggy · Zomato`
  - Patties → `Quantity: 2`
  - Bottom bun → `Delivery: Hostel`
  Keep only labels that fit without overlap (about 4 left, 4 right); drop the rest.
- Labels fade in by scroll progress. Leaders must stay attached to the right ingredient and never cross.

### Section 03, cream
- Label: `03 · YOUR TABLE`. Headline centered: `YOUR TABLE IS WAITING.`
- The layers reassemble into the complete burger (bottom bun first, patties, cheese, veg, sauce, top bun lands last).
- Beside it, a floating card labelled DEMO: `Swiggy ₹190` / `Zomato ₹175 · CHEAPEST` / `SIMULATED PRICES · NOT REAL`. Prices count up, CHEAPEST appears last.
- Outlined pill: `START ORDERING →` goes to `/assistant`. Use a terracotta wipe or fade page transition.

### Header
Logo: serif `Meal` + italic `mate`, subtitle `voice food assistant`. Center: HOME, HOW IT WORKS, ASSISTANT. Right: pill `START ORDER`, hamburger on mobile (overlay, Escape closes, focus trap, scroll lock). Text colour adapts to the section behind it. Language switcher (मराठी / हिन्दी / English) via `src/i18n.ts`.

## Assets (important)
The reference uses photographic cutouts. We have no stock access and no CDN allowed.
- The assembled burger is built from these layers, which live in `frontend/public/images/dish/` as transparent WebP, max ~800px, under 150 KB each: `top-bun.webp`, `sauce.webp`, `lettuce.webp`, `tomato.webp`, `pickles.webp`, `onions.webp`, `cheese.webp`, `patty.webp` (reused twice), `bottom-bun.webp`.
- If an image file is missing, render a polished inline-SVG placeholder for that layer so the page and the build never break. Assets must be committed to the repo.
- Use `<img>` with fixed width/height and alt text. Do not use one flat burger image for the animation.
- Image generation prompt template for me to run myself: "side-view isolated {burger layer} for a premium burger campaign, soft studio light, transparent background, no text".

## Animation implementation
- GSAP + ScrollTrigger (free to use; add it as the only animation dependency). One pinned stage for sections 1 to 3, a single scrubbed timeline (`scrub: 1`), `gsap.context()` with cleanup, `invalidateOnRefresh: true`, `gsap.matchMedia()`.
- Animate only x, y, rotation, scale, opacity. `will-change: transform` only on the layers.
- Background colour terracotta to cream is interpolated by the same timeline.
- Section indicator, dots, progress line and header colour all derive from scroll progress.
- Different distance and rotation per layer, layers stay near the dish (no random flying).
- Mobile: no pin, shorter ranges, labels below the dish, hide some leaders, no horizontal overflow.
- `prefers-reduced-motion`: static assembled burger, simple fades only, all CTAs work.
- Never block the CTA: it must be clickable and keyboard-focusable on every section.

## Rules
- Fonts via `@fontsource/playfair-display` and `@fontsource/inter`. No external URLs.
- Backend must serve `index.html` for non-/api GET requests so `/assistant` works on refresh.
- No console errors, no lorem ipsum, no dead buttons.

## Done means
`npm run build` passes, `docker compose up --build` works with no `.env`, scrolling plays the sequence forward and backward smoothly, both CTAs open `/assistant`, mobile and reduced-motion checked.

## Time box
If the scrub animation is not smooth by 20:00 IST, switch to a static assembled burger with a simple fade-in per section and ship.
