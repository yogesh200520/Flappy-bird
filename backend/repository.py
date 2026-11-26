"""Data access layer for the Flappy Bird API (PostgreSQL via psycopg2)."""
import logging
import time
from contextlib import contextmanager

log = logging.getLogger("flappy.repository")

SCHEMA = """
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
"""


class UserExistsError(Exception):
    """Raised when username or email is already taken. `field` says which."""

    def __init__(self, field):
        super().__init__(f"{field} already exists")
        self.field = field


class PostgresRepository:
    def __init__(self, dsn, minconn=1, maxconn=10, retries=30, delay=2):
        import psycopg2.pool

        last_error = None
        for attempt in range(1, retries + 1):
            try:
                self._pool = psycopg2.pool.ThreadedConnectionPool(minconn, maxconn, dsn)
                break
            except psycopg2.OperationalError as exc:
                last_error = exc
                log.warning("database not ready (attempt %s/%s): %s", attempt, retries, exc)
                time.sleep(delay)
        else:
            raise RuntimeError(f"could not connect to database: {last_error}")

    @contextmanager
    def _cursor(self):
        from psycopg2.extras import RealDictCursor

        conn = self._pool.getconn()
        try:
            with conn:  # commit on success, rollback on error
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    yield cur
        finally:
            self._pool.putconn(conn, close=bool(conn.closed))

    def ensure_schema(self):
        with self._cursor() as cur:
            cur.execute(SCHEMA)

    def ping(self):
        try:
            with self._cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
            return True
        except Exception:  # noqa: BLE001 - health check must never raise
            return False

    def create_user(self, username, email, password_hash):
        import psycopg2.errors

        try:
            with self._cursor() as cur:
                cur.execute(
                    "INSERT INTO users (username, email, password_hash) "
                    "VALUES (%s, %s, %s) RETURNING id, username, email, created_at",
                    (username, email, password_hash),
                )
                user = cur.fetchone()
                cur.execute(
                    "INSERT INTO game_scores (user_id) VALUES (%s)", (user["id"],)
                )
                return user
        except psycopg2.errors.UniqueViolation as exc:
            constraint = (exc.diag.constraint_name or "").lower()
            raise UserExistsError("email" if "email" in constraint else "username") from exc

    def get_user_by_username(self, username):
        with self._cursor() as cur:
            cur.execute(
                "SELECT id, username, email, password_hash, created_at "
                "FROM users WHERE lower(username) = lower(%s)",
                (username,),
            )
            return cur.fetchone()

    def get_user_by_id(self, user_id):
        with self._cursor() as cur:
            cur.execute(
                "SELECT id, username, email, created_at FROM users WHERE id = %s",
                (user_id,),
            )
            return cur.fetchone()

    def record_score(self, user_id, score):
        with self._cursor() as cur:
            cur.execute(
                "INSERT INTO game_history (user_id, score) VALUES (%s, %s)",
                (user_id, score),
            )
            cur.execute(
                "INSERT INTO game_scores (user_id, current_score, highest_score, updated_at) "
                "VALUES (%s, %s, %s, now()) "
                "ON CONFLICT (user_id) DO UPDATE SET "
                "  current_score = EXCLUDED.current_score, "
                "  highest_score = GREATEST(game_scores.highest_score, EXCLUDED.highest_score), "
                "  updated_at = now() "
                "RETURNING current_score, highest_score, updated_at",
                (user_id, score, score),
            )
            return cur.fetchone()

    def get_user_scores(self, user_id):
        with self._cursor() as cur:
            cur.execute(
                "SELECT current_score, highest_score, updated_at "
                "FROM game_scores WHERE user_id = %s",
                (user_id,),
            )
            row = cur.fetchone() or {"current_score": 0, "highest_score": 0, "updated_at": None}
            cur.execute(
                "SELECT count(*) AS games_played FROM game_history WHERE user_id = %s",
                (user_id,),
            )
            row["games_played"] = cur.fetchone()["games_played"]
            return row

    def leaderboard(self, limit):
        with self._cursor() as cur:
            cur.execute(
                "SELECT u.username, gs.highest_score, gs.updated_at "
                "FROM game_scores gs JOIN users u ON u.id = gs.user_id "
                "WHERE gs.highest_score > 0 "
                "ORDER BY gs.highest_score DESC, gs.updated_at ASC LIMIT %s",
                (limit,),
            )
            return cur.fetchall()

    def history(self, user_id, limit):
        with self._cursor() as cur:
            cur.execute(
                "SELECT id, score, played_at FROM game_history "
                "WHERE user_id = %s ORDER BY played_at DESC, id DESC LIMIT %s",
                (user_id, limit),
            )
            return cur.fetchall()
