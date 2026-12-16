-- Recommendation events and contextual bandit statistics per dish and IST meal slot

CREATE TABLE IF NOT EXISTS user_food_events (
    id BIGSERIAL PRIMARY KEY,
    user_id TEXT,
    session_id TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK (
        event_type IN ('view_breakdown', 'add_to_cart', 'order_confirmed', 'search_click', 'dismiss')
    ),
    listing_id INTEGER NOT NULL,
    dish_name TEXT NOT NULL,
    cuisine TEXT NOT NULL DEFAULT '',
    diet_type TEXT NOT NULL DEFAULT 'veg',
    price_paise INTEGER NOT NULL DEFAULT 0,
    meal_slot TEXT NOT NULL DEFAULT 'lunch',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS user_food_events_user_idx
    ON user_food_events (user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS user_food_events_session_idx
    ON user_food_events (session_id, created_at DESC);

CREATE TABLE IF NOT EXISTS dish_bandit_stats (
    listing_id INTEGER NOT NULL,
    meal_slot TEXT NOT NULL,
    impressions INTEGER NOT NULL DEFAULT 0,
    conversions INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (listing_id, meal_slot)
);
