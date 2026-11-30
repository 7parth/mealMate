# MealMate AI Project Blueprint

Nov 29, 2026 · @Parth

## Core logic

MealMate AI turns one spoken request into a compared, confirmed demo order. The prototype uses mock Swiggy (demo) and Zomato (demo) data, with no real orders or payments.

1. The language model only interprets speech and words replies. Code does all price arithmetic.
2. Final price = items + delivery fee + platform fee + packaging + tax − discount.
3. Essentials are dish, quantity and address. Quantity defaults to one, and the agent says so.
4. The agent never guesses dish, quantity or address.
5. An order needs an explicit yes after a full read-back.
6. If one platform's data is unavailable, no overall cheapest option is claimed.

## Technologies

The proposed stack is a Next.js front end with a Python back end.

| Layer | Choice | Purpose |
| --- | --- | --- |
| Front end | Next.js, React | Mobile web screen and microphone |
| Speech to text | Browser speech recognition, replaceable | Marathi, Hindi, English input; accuracy needs testing |
| Text to speech | Browser speech synthesis | Spoken replies; voice availability varies by device |
| API | FastAPI | Sessions, search, cart, orders |
| Agent | LangGraph, LangChain | Conversation states and tool calls |
| Language model | Any model with structured output | Extract intent and details |
| Database | PostgreSQL | Mock menus, preferences, carts, demo orders |
| Deployment | Docker, AWS EC2 | Hosting the demo |

## UI

One screen, led by a large microphone button. Every spoken reply also appears as text.

| Area (top to bottom) | Shows | Actions |
| --- | --- | --- |
| Header | MealMate AI, demo label, delivery address | Change address |
| Conversation | Live transcript and agent reply | Correct by voice or text |
| Results | Up to three cards: dish, restaurant, platform, total, rating, time | Say "second one" or tap |
| Cart | Items, price breakdown, group shares | Add, remove, change quantity |
| Confirmation | Items, address, platform, final total | Say yes or cancel |
| Bottom bar | Microphone state: idle, listening, thinking, speaking | Tap to talk or stop |
| Demo controls | Noise, low confidence, platform failure | Simulate each case |

## System architecture design

&#91;embedded content: system architecture\]

Platform adapters isolate data sources, so an authorized integration could later replace mock data.

## Core algorithm

Filter by what the user asked, price every valid option, then rank by final total.

```python
def recommend(request, platforms):
    missing = missing_essentials(request)   # dish, quantity, address
    if missing:
        return ask(missing[0])              # one question at a time

    options = []
    for platform in platforms.available():
        for offer in platform.search(request.dish, request.address):
            if not matches(offer, request.preferences):
                continue
            subtotal = offer.item_price * request.quantity
            discount = best_eligible_coupon(offer, subtotal)
            total = (subtotal + offer.delivery + offer.platform_fee
                     + offer.packaging + offer.tax - discount)
            options.append((total, offer.eta, -offer.rating, offer))

    options.sort(key=lambda o: o[:3])       # cheapest, then faster, then rated
    within = [o for o in options
              if request.budget is None or o[0] <= request.budget]
    if within:
        return present(within[:3], partial=platforms.any_down())
    return offer_closest(options[:1])       # say which limit cannot be met
```

Tax comes ready from the mock data. A real integration must follow each platform's own tax and coupon rules. Group orders sum all items first, then split fees equally.

## Revision

Each version ships only after its check passes.

| Version | Scope | Check to pass |
| --- | --- | --- |
| V1 | Typed input, mock data, price engine | Totals match hand calculations |
| V2 | Voice in and out, confirmation | Full journey works; no order without a clear yes |
| V3 | Mixed language, noise, corrections, group orders | At least 95% of key details correct at read-back |
| V4 | Four-week pilot, 100 users in Pune | 80% reach a correct cart without typing; median under 90 seconds; 40% return in week four |

After each round, review misheard phrases, add them to the test set and rerun all earlier checks.

## Project flow

&#91;embedded content: project flow\

Saying cancel at any step stops the action. Unclear speech gets one repeat request, then tappable choices and typing after a second failure.

Build order: mock data and price engine, API and agent, screen, voice, error cases, then testing and pilot.
