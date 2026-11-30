# Seed data

Generates the simulated dataset in `data/` for MealMate.

## Steps

1. Load the `mealmate-price-engine` skill and follow its data shapes exactly.
2. Create `data/restaurants.json` with 8 restaurants (name, area, rating, etaMin for each platform).
3. Create `data/dishes.json` with 40 dishes across the 8 restaurants: mix of veg and non-veg, include biryani, thali, roti, paneer, dal, dosa, noodles, sandwiches. Give each dish aliases in English, Marathi and Hindi (Devanagari).
4. Create `data/platform_prices.json` so most dishes are listed on both Swiggy and Zomato with different prices.
5. Create `data/fees.json` with delivery, platformFee, packaging and taxPct per restaurant per platform.
6. Create `data/coupons.json` with about 6 coupons (flat and percent, with minOrder and maxDiscount).
7. Include this showcase case: "Veg Biryani" at one restaurant. Swiggy: food 149, delivery 20, other fees 21, total 190. Zomato: food 155, delivery 10, other fees 10, total 175. Zomato must win.
8. Mark everything as simulated in a top-level `_note` field. Never use real brand data or real prices.
9. Run `cd backend && npm test` and confirm the price tests pass on the new data.
