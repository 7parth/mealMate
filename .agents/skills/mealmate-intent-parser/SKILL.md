---
name: mealmate-intent-parser
description: Use when writing or changing intent extraction for MealMate, including the rule-based Marathi/Hindi/English parser, the optional Groq LLM extraction, the /api/chat contract, and their tests.
---

# Intent parsing for MealMate

The parser must work with ZERO API keys. The LLM is an optional upgrade, never a requirement.

## Chat contract

`POST /api/chat` with `{ message, language?, sessionId? }` returns `{ reply, intent, options?, cart?, needsConfirm?, orderId?, mode }` where `mode` is `"ai"` or `"offline"`.

## Intent schema

```
{
  intent: "search_food" | "add_item" | "remove_item" | "set_address" | "confirm_order" | "cancel" | "help" | "unknown",
  dish: string | null,
  foodType: "veg" | "nonveg" | null,
  budget: number | null,
  quantity: number,            // default 1
  items: [{ name, quantity }], // for add/remove
  address: string | null,
  language: "mr" | "hi" | "en",
  confidence: number           // 0..1
}
```

## Rule-based parser (`backend/src/ai/rules.js`)

1. Normalize: lowercase, trim, convert Devanagari digits (०-९) to 0-9, strip punctuation except `₹`.
2. Language: any Devanagari character means Marathi or Hindi. Marathi markers: `मला`, `आहे`, `हवी`, `हवे`, `च्या आत`, `नको`, `होय`. Otherwise Hindi markers: `मुझे`, `चाहिए`, `के अंदर`, `नहीं`. Else English.
3. Budget: number followed by `रुपय...`, `₹`, `rs`, `rupees` and then `च्या आत`, `च्या खाली`, `के अंदर`, `तक`, `under`, `below`, `within`. Also `under 200`, `₹200 पेक्षा कमी`.
4. Food type: veg words `veg`, `व्हेज`, `वेज`, `शाकाहारी`; non-veg words `non veg`, `nonveg`, `नॉन व्हेज`, `chicken`, `चिकन`, `egg`, `अंडा`.
5. Quantity: digits or number words in English, Hindi (एक दो तीन चार पाँच) and Marathi (एक दोन तीन चार पाच). Also `dinner for two` means quantity 2.
6. Verbs: add (`add`, `जोडा`, `जोड`, `डालो`, `ऐड`), remove (`remove`, `काढा`, `हटाओ`), confirm (`yes`, `हो`, `होय`, `हाँ`, `ठीक आहे`, `place order`), cancel (`no`, `नको`, `नहीं`, `cancel`, `रद्द`).
7. Address words: `hostel`, `होस्टेल`, `home`, `घर`, `office`, `ऑफिस`.
8. Dish match: score each dish alias by normalized token overlap (write it yourself, or use `fuse.js` if you accept the dependency). Pick the best score above a threshold, otherwise `dish: null` and ask the user which dish.

## Optional LLM extraction (`backend/src/ai/llm.js`)

- Only if `GROQ_API_KEY` is set. Use Groq's OpenAI-compatible chat endpoint with temperature 0 and JSON-only output. Check the current model name in the Groq console docs, do not guess.
- Validate the result against the schema above. On timeout (4 seconds), error or invalid JSON, fall back to the rule-based parser. Set `mode: "offline"` in the response when rules were used.
- The prompt tells the model to return only the schema JSON and never to mention prices.

## Tests (`backend/test/intent.test.js`, `node:test`)

At least these phrases must parse correctly without any key:

- `मला २०० रुपयांच्या आत व्हेज बिर्याणी हवी आहे` -> search_food, veg, budget 200, qty 1, language mr
- `Find me a veg biryani under ₹200` -> search_food, veg, budget 200, en
- `मुझे 150 के अंदर पनीर चाहिए` -> search_food, budget 150, hi
- `Ek veg biryani under 200` -> search_food, veg, budget 200, qty 1
- `Add two rotis` -> add_item, items [{ rotis, 2 }]
- `Hostel` -> set_address, address hostel
- `Yes` / `होय` -> confirm_order
- `नको` / `cancel` -> cancel
- `I want dinner for two, vegetarian, under 400` -> search_food, veg, budget 400, qty 2
