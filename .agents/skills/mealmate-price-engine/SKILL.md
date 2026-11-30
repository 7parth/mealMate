---
name: mealmate-price-engine
description: Use when writing or changing price calculation, platform comparison, ranking, coupons, cart totals, the seed data shape, or their unit tests in MealMate.
---

# Price engine for MealMate

All numbers come from deterministic code. The LLM never computes or guesses prices. All data is SIMULATED and must be labelled so in the UI.

## Seed data shape (`data/`)

- `restaurants.json`: `[{ id, name, area, rating, etaMin: { swiggy, zomato } }]`
- `dishes.json`: `[{ id, restaurantId, name, aliases: ["veg biryani","व्हेज बिर्याणी","वेज बिरयानी"], veg: true, category }]`
- `platform_prices.json`: `{ swiggy: { "<dishId>": price }, zomato: { "<dishId>": price } }`. Same dish, different prices.
- `fees.json`: `{ "<restaurantId>": { swiggy: { delivery, platformFee, packaging, taxPct }, zomato: { ... } } }`
- `coupons.json`: `[{ code, platform, type: "flat"|"percent", value, minOrder, maxDiscount }]`

Size: 8 restaurants, 40 dishes. Mix veg and non-veg. Include one dish where Zomato is cheaper and one where Swiggy is cheaper.

## Formula (whole rupees, round half up at each tax/discount step)

```
subtotal = sum(price * qty)
tax      = round(taxPct/100 * (subtotal + packaging))
discount = best eligible coupon (respect minOrder and maxDiscount)
total    = max(0, subtotal + delivery + platformFee + packaging + tax - discount)
```

Return a breakdown object `{ subtotal, delivery, platformFee, packaging, tax, discount, total }` for each platform, so the UI can show it.

## Ranking

1. Filter by veg/non-veg and by `budget` (compare against `total`, not menu price).
2. Sort by `total` ascending, then `etaMin`, then rating.
3. Return the top 3 with `{ restaurant, dish, platform, breakdown, etaMin, cheapest: boolean, savesVsOther }`.
4. If nothing fits the budget, return the 3 closest with `overBudgetBy`.

## Cart

Cart is per session: `{ restaurantId, platform, items: [{ dishId, qty }] }`. Adding an item from another restaurant asks before replacing. Every change recalculates totals through the same function.

## Tests (`backend/test/price.test.js`, use built-in `node:test`, no extra deps)

- Fixture A (Swiggy): food 149, delivery 20, platformFee+packaging 21, taxPct 0, no coupon -> total 190.
- Fixture B (Zomato): food 155, delivery 10, platformFee+packaging 10, taxPct 0 -> total 175.
- Ranking puts Zomato first for that case and `savesVsOther` is 15.
- Coupon below `minOrder` is ignored; `maxDiscount` is respected; total never goes below 0.
- Quantity 2 doubles the subtotal but charges delivery once.
