-- Campus Dabba subscription meal tables (all monetary amounts in integer paise)

CREATE TABLE IF NOT EXISTS campus_kitchens (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    campus_zone TEXT NOT NULL,
    hygiene_badge TEXT NOT NULL CHECK (hygiene_badge IN ('verified', 'pending')),
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS drop_points (
    id TEXT PRIMARY KEY,
    campus_zone TEXT NOT NULL,
    label TEXT NOT NULL,
    delivery_window_start TIME NOT NULL,
    delivery_window_end TIME NOT NULL
);

CREATE TABLE IF NOT EXISTS meal_plans (
    id TEXT PRIMARY KEY,
    kitchen_id TEXT NOT NULL REFERENCES campus_kitchens(id),
    meal_type TEXT NOT NULL CHECK (meal_type IN ('lunch', 'dinner')),
    price_per_meal_paise INTEGER NOT NULL,
    days_per_week INTEGER NOT NULL CHECK (days_per_week BETWEEN 1 AND 7),
    menu_json JSONB NOT NULL,
    all_inclusive BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS subscriptions (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    plan_id TEXT NOT NULL REFERENCES meal_plans(id),
    drop_point_id TEXT NOT NULL REFERENCES drop_points(id),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    meals_remaining INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'paused', 'cancelled')),
    squad_id TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS dabba_credits (
    session_id TEXT PRIMARY KEY,
    balance_paise INTEGER NOT NULL DEFAULT 0,
    meals_remaining INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS dabba_squads (
    id TEXT PRIMARY KEY,
    invite_code TEXT UNIQUE NOT NULL,
    drop_point_id TEXT NOT NULL REFERENCES drop_points(id),
    member_session_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS menu_votes (
    id BIGSERIAL PRIMARY KEY,
    session_id TEXT NOT NULL,
    plan_id TEXT NOT NULL REFERENCES meal_plans(id),
    week_start DATE NOT NULL,
    item_key TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (session_id, plan_id, week_start, item_key)
);

CREATE INDEX IF NOT EXISTS subscriptions_session_idx ON subscriptions (session_id);
CREATE INDEX IF NOT EXISTS menu_votes_plan_week_idx ON menu_votes (plan_id, week_start);
