"""In-memory repository used by unit tests (no PostgreSQL needed)."""
from datetime import datetime, timezone

from repository import UserExistsError


class MemoryRepository:
    def __init__(self, healthy=True):
        self.healthy = healthy
        self.users = {}
        self.scores = {}
        self.games = []
        self._next_user = 1
        self._next_game = 1
        self._tick = 0

    def _now(self):
        self._tick += 1  # strictly increasing so ordering is deterministic
        return datetime(2026, 1, 1, tzinfo=timezone.utc).replace(microsecond=self._tick)

    def ping(self):
        return self.healthy

    def create_user(self, username, email, password_hash):
        for u in self.users.values():
            if u["username"].lower() == username.lower():
                raise UserExistsError("username")
            if u["email"] == email:
                raise UserExistsError("email")
        user = {
            "id": self._next_user,
            "username": username,
            "email": email,
            "password_hash": password_hash,
            "created_at": self._now(),
        }
        self.users[user["id"]] = user
        self.scores[user["id"]] = {"current_score": 0, "highest_score": 0, "updated_at": self._now()}
        self._next_user += 1
        return {k: v for k, v in user.items() if k != "password_hash"}

    def get_user_by_username(self, username):
        for u in self.users.values():
            if u["username"].lower() == username.lower():
                return dict(u)
        return None

    def get_user_by_id(self, user_id):
        u = self.users.get(user_id)
        if not u:
            return None
        return {k: v for k, v in u.items() if k != "password_hash"}

    def record_score(self, user_id, score):
        now = self._now()
        self.games.append({"id": self._next_game, "user_id": user_id, "score": score, "played_at": now})
        self._next_game += 1
        row = self.scores[user_id]
        row["current_score"] = score
        row["highest_score"] = max(row["highest_score"], score)
        row["updated_at"] = now
        return dict(row)

    def get_user_scores(self, user_id):
        row = dict(self.scores[user_id])
        row["games_played"] = sum(1 for g in self.games if g["user_id"] == user_id)
        return row

    def leaderboard(self, limit):
        rows = [
            {
                "username": self.users[uid]["username"],
                "highest_score": s["highest_score"],
                "updated_at": s["updated_at"],
            }
            for uid, s in self.scores.items()
            if s["highest_score"] > 0
        ]
        rows.sort(key=lambda r: (-r["highest_score"], r["updated_at"]))
        return rows[:limit]

    def history(self, user_id, limit):
        rows = [g for g in self.games if g["user_id"] == user_id]
        rows.sort(key=lambda g: (g["played_at"], g["id"]), reverse=True)
        return [{"id": g["id"], "score": g["score"], "played_at": g["played_at"]} for g in rows[:limit]]
