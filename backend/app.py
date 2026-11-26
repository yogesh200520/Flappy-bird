"""Flappy Bird REST API (Flask)."""
import logging
import os
import re
import sys
import threading
import time
from datetime import datetime
from functools import wraps

from flask import Flask, Response, g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from repository import PostgresRepository, UserExistsError

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_SCORE = 10000

OPENAPI = {
    "openapi": "3.0.3",
    "info": {
        "title": "Flappy Bird API",
        "version": "1.0.0",
        "description": "REST API for the three-tier Flappy Bird DevOps practice app.",
    },
    "paths": {
        "/health": {"get": {"summary": "Health check (includes database)", "tags": ["ops"]}},
        "/livez": {"get": {"summary": "Liveness probe (no database call)", "tags": ["ops"]}},
        "/metrics": {"get": {"summary": "Prometheus metrics", "tags": ["ops"]}},
        "/api/auth/register": {
            "post": {
                "summary": "Register. Body: {username, email, password}",
                "tags": ["auth"],
            }
        },
        "/api/auth/login": {
            "post": {
                "summary": "Login. Body: {username, password}. Returns a bearer token",
                "tags": ["auth"],
            }
        },
        "/api/auth/me": {"get": {"summary": "Current user (auth required)", "tags": ["auth"]}},
        "/api/scores": {
            "post": {
                "summary": "Save a finished game. Body: {score} (auth required)",
                "tags": ["scores"],
            }
        },
        "/api/scores/me": {
            "get": {
                "summary": "Current score, highest score and games played (auth required)",
                "tags": ["scores"],
            }
        },
        "/api/leaderboard": {
            "get": {"summary": "Global leaderboard. Query: limit (1-100, default 10)", "tags": ["scores"]}
        },
        "/api/history": {
            "get": {
                "summary": "Game history of the current user. Query: limit (1-100, default 20)",
                "tags": ["scores"],
            }
        },
    },
}


class Metrics:
    """Tiny Prometheus text-format exporter (no extra dependency)."""

    def __init__(self):
        self._lock = threading.Lock()
        self.requests = {}
        self.duration_sum = 0.0
        self.duration_count = 0
        self.counters = {"flappy_registrations_total": 0, "flappy_scores_submitted_total": 0}

    def observe(self, method, endpoint, status, seconds):
        with self._lock:
            key = (method, endpoint, str(status))
            self.requests[key] = self.requests.get(key, 0) + 1
            self.duration_sum += seconds
            self.duration_count += 1

    def inc(self, name):
        with self._lock:
            self.counters[name] += 1

    def render(self):
        lines = [
            "# HELP flappy_http_requests_total Total HTTP requests.",
            "# TYPE flappy_http_requests_total counter",
        ]
        with self._lock:
            for (method, endpoint, status), count in sorted(self.requests.items()):
                lines.append(
                    f'flappy_http_requests_total{{method="{method}",endpoint="{endpoint}",'
                    f'status="{status}"}} {count}'
                )
            lines += [
                "# HELP flappy_http_request_duration_seconds Request duration.",
                "# TYPE flappy_http_request_duration_seconds summary",
                f"flappy_http_request_duration_seconds_sum {self.duration_sum:.6f}",
                f"flappy_http_request_duration_seconds_count {self.duration_count}",
            ]
            for name, value in self.counters.items():
                lines += [f"# TYPE {name} counter", f"{name} {value}"]
        lines += ["# TYPE flappy_up gauge", "flappy_up 1"]
        return "\n".join(lines) + "\n"


def _iso(value):
    return value.isoformat() if isinstance(value, datetime) else value


def _clamp_limit(raw, default):
    try:
        value = int(raw) if raw is not None else default
    except ValueError:
        return default
    return max(1, min(value, 100))


def build_repository_from_env():
    dsn = (
        f"host={os.environ.get('DB_HOST', 'localhost')} "
        f"port={os.environ.get('DB_PORT', '5432')} "
        f"dbname={os.environ['DB_NAME']} "
        f"user={os.environ['DB_USER']} "
        f"password={os.environ['DB_PASSWORD']}"
    )
    repo = PostgresRepository(dsn)
    repo.ensure_schema()
    return repo


def create_app(repo=None, config=None):
    app = Flask(__name__)
    config = config or {}
    secret = config.get("SECRET_KEY") or os.environ.get("SECRET_KEY")
    if not secret:
        raise RuntimeError("SECRET_KEY environment variable is required")
    app.config["SECRET_KEY"] = secret
    app.config["TOKEN_MAX_AGE"] = int(
        config.get("TOKEN_MAX_AGE") or os.environ.get("TOKEN_MAX_AGE_SECONDS", 86400)
    )
    cors_origins = config.get("CORS_ORIGINS") or os.environ.get("CORS_ORIGINS", "*")

    if repo is None:
        repo = build_repository_from_env()
    app.repo = repo
    serializer = URLSafeTimedSerializer(secret, salt="flappy-auth")
    metrics = Metrics()
    app.metrics = metrics

    logging.basicConfig(
        stream=sys.stdout,
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    access_log = logging.getLogger("flappy.access")

    # ---------- middleware ----------
    @app.before_request
    def _start_timer():
        g.start = time.perf_counter()

    @app.after_request
    def _after(response):
        elapsed = time.perf_counter() - g.get("start", time.perf_counter())
        endpoint = request.url_rule.rule if request.url_rule else "unmatched"
        metrics.observe(request.method, endpoint, response.status_code, elapsed)
        if request.path not in ("/health", "/livez", "/metrics"):
            access_log.info(
                "%s %s %s %.1fms", request.method, request.path, response.status_code, elapsed * 1000
            )
        response.headers["Access-Control-Allow-Origin"] = cors_origins
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        return response

    @app.route("/api/<path:_any>", methods=["OPTIONS"])
    def _preflight(_any):
        return ("", 204)

    # ---------- helpers ----------
    def error(message, status):
        return jsonify({"error": message}), status

    def auth_required(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            header = request.headers.get("Authorization", "")
            if not header.startswith("Bearer "):
                return error("authentication required", 401)
            try:
                data = serializer.loads(header[7:], max_age=app.config["TOKEN_MAX_AGE"])
            except SignatureExpired:
                return error("token expired", 401)
            except BadSignature:
                return error("invalid token", 401)
            user = repo.get_user_by_id(data.get("uid"))
            if not user:
                return error("user not found", 401)
            g.user = user
            return view(*args, **kwargs)

        return wrapper

    def public_user(user):
        return {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "created_at": _iso(user["created_at"]),
        }

    # ---------- ops ----------
    @app.get("/livez")
    def livez():
        return jsonify({"status": "ok"})

    @app.get("/health")
    def health():
        db_ok = repo.ping()
        body = {"status": "ok" if db_ok else "degraded", "database": "up" if db_ok else "down"}
        return jsonify(body), (200 if db_ok else 503)

    @app.get("/metrics")
    def metrics_endpoint():
        return Response(metrics.render(), mimetype="text/plain; version=0.0.4")

    @app.get("/api/openapi.json")
    def openapi_json():
        return jsonify(OPENAPI)

    @app.get("/api/docs")
    def docs():
        rows = []
        for path, methods in OPENAPI["paths"].items():
            for method, info in methods.items():
                rows.append(
                    f"<tr><td><b>{method.upper()}</b></td><td><code>{path}</code></td>"
                    f"<td>{info['summary']}</td></tr>"
                )
        html = (
            "<!doctype html><html><head><meta charset='utf-8'><title>Flappy Bird API</title>"
            "<style>body{font-family:sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem}"
            "table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:6px 10px;"
            "text-align:left}th{background:#f2f2f2}</style></head><body>"
            f"<h1>{OPENAPI['info']['title']} v{OPENAPI['info']['version']}</h1>"
            f"<p>{OPENAPI['info']['description']}</p>"
            "<p>Authenticated routes need the header <code>Authorization: Bearer &lt;token&gt;</code> "
            "(get a token from <code>/api/auth/login</code>). Raw spec: "
            "<a href='/api/openapi.json'>/api/openapi.json</a></p>"
            "<table><tr><th>Method</th><th>Path</th><th>Description</th></tr>"
            + "".join(rows)
            + "</table></body></html>"
        )
        return Response(html, mimetype="text/html")

    # ---------- auth ----------
    @app.post("/api/auth/register")
    def register():
        data = request.get_json(silent=True) or {}
        username = str(data.get("username", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        if not USERNAME_RE.match(username):
            return error("username must be 3-30 characters: letters, numbers, underscore", 400)
        if not EMAIL_RE.match(email) or len(email) > 255:
            return error("a valid email is required", 400)
        if len(password) < 8:
            return error("password must be at least 8 characters", 400)
        if repo.get_user_by_username(username):
            return error("username already exists", 409)
        try:
            user = repo.create_user(username, email, generate_password_hash(password))
        except UserExistsError as exc:
            return error(f"{exc.field} already exists", 409)
        metrics.inc("flappy_registrations_total")
        return jsonify({"user": public_user(user)}), 201

    @app.post("/api/auth/login")
    def login():
        data = request.get_json(silent=True) or {}
        username = str(data.get("username", "")).strip()
        password = str(data.get("password", ""))
        user = repo.get_user_by_username(username) if username else None
        if not user or not check_password_hash(user["password_hash"], password):
            return error("invalid username or password", 401)
        token = serializer.dumps({"uid": user["id"]})
        return jsonify({"token": token, "user": public_user(user)})

    @app.get("/api/auth/me")
    @auth_required
    def me():
        return jsonify({"user": public_user(g.user)})

    # ---------- scores ----------
    @app.post("/api/scores")
    @auth_required
    def save_score():
        data = request.get_json(silent=True) or {}
        score = data.get("score")
        if isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= MAX_SCORE:
            return error(f"score must be an integer between 0 and {MAX_SCORE}", 400)
        row = repo.record_score(g.user["id"], score)
        metrics.inc("flappy_scores_submitted_total")
        return (
            jsonify(
                {
                    "current_score": row["current_score"],
                    "highest_score": row["highest_score"],
                    "updated_at": _iso(row["updated_at"]),
                }
            ),
            201,
        )

    @app.get("/api/scores/me")
    @auth_required
    def my_scores():
        row = repo.get_user_scores(g.user["id"])
        return jsonify(
            {
                "username": g.user["username"],
                "current_score": row["current_score"],
                "highest_score": row["highest_score"],
                "games_played": row["games_played"],
                "updated_at": _iso(row["updated_at"]),
            }
        )

    @app.get("/api/leaderboard")
    def leaderboard():
        limit = _clamp_limit(request.args.get("limit"), 10)
        rows = repo.leaderboard(limit)
        return jsonify(
            {
                "leaderboard": [
                    {
                        "rank": i,
                        "username": r["username"],
                        "highest_score": r["highest_score"],
                        "updated_at": _iso(r["updated_at"]),
                    }
                    for i, r in enumerate(rows, start=1)
                ]
            }
        )

    @app.get("/api/history")
    @auth_required
    def history():
        limit = _clamp_limit(request.args.get("limit"), 20)
        rows = repo.history(g.user["id"], limit)
        return jsonify(
            {
                "history": [
                    {"id": r["id"], "score": r["score"], "played_at": _iso(r["played_at"])}
                    for r in rows
                ]
            }
        )

    return app
