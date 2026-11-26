-- Flappy Bird schema. Runs automatically on first start of the PostgreSQL
-- container (mounted into /docker-entrypoint-initdb.d). The backend also runs
-- the same statements on startup, so this file is safe to apply repeatedly.

CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    username      VARCHAR(30)  NOT NULL UNIQUE,
    email         VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS game_scores (
    user_id       INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    current_score INTEGER     NOT NULL DEFAULT 0,
    highest_score INTEGER     NOT NULL DEFAULT 0,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS game_history (
    id        BIGSERIAL PRIMARY KEY,
    user_id   INTEGER     NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    score     INTEGER     NOT NULL,
    played_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_game_history_user_played
    ON game_history (user_id, played_at DESC);
CREATE INDEX IF NOT EXISTS idx_game_scores_highest
    ON game_scores (highest_score DESC);
