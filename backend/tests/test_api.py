import pytest

from app import create_app
from tests.fakes import MemoryRepository

PASSWORD = "correct-horse-battery"


@pytest.fixture
def repo():
    return MemoryRepository()


@pytest.fixture
def client(repo):
    app = create_app(repo=repo, config={"SECRET_KEY": "test-secret"})
    return app.test_client()


def register(client, username="alice", email="alice@example.com", password=PASSWORD):
    return client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": password},
    )


def login_headers(client, username="alice", email="alice@example.com"):
    register(client, username, email)
    res = client.post("/api/auth/login", json={"username": username, "password": PASSWORD})
    return {"Authorization": f"Bearer {res.get_json()['token']}"}


# ---------- ops ----------
def test_health_ok(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok", "database": "up"}


def test_health_reports_database_down(repo, client):
    repo.healthy = False
    res = client.get("/health")
    assert res.status_code == 503
    assert res.get_json()["database"] == "down"


def test_livez_never_touches_database(repo, client):
    repo.healthy = False
    assert client.get("/livez").status_code == 200


def test_docs_and_openapi(client):
    assert b"/api/leaderboard" in client.get("/api/docs").data
    assert client.get("/api/openapi.json").get_json()["info"]["title"] == "Flappy Bird API"


def test_metrics_counts_requests(client):
    client.get("/health")
    body = client.get("/metrics").get_data(as_text=True)
    assert 'flappy_http_requests_total{method="GET",endpoint="/health",status="200"} 1' in body
    assert "flappy_up 1" in body


def test_secret_key_is_required(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        create_app(repo=MemoryRepository())


# ---------- auth ----------
def test_register_success_does_not_leak_password(client):
    res = register(client)
    assert res.status_code == 201
    user = res.get_json()["user"]
    assert user["username"] == "alice"
    assert "password" not in str(user).lower()


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "ab", "email": "a@example.com", "password": PASSWORD},
        {"username": "bad name!", "email": "a@example.com", "password": PASSWORD},
        {"username": "alice", "email": "not-an-email", "password": PASSWORD},
        {"username": "alice", "email": "a@example.com", "password": "short"},
        {},
    ],
)
def test_register_validation(client, payload):
    assert client.post("/api/auth/register", json=payload).status_code == 400


def test_register_duplicate_username_and_email(client):
    register(client)
    assert register(client, email="other@example.com").status_code == 409
    assert register(client, username="bob").status_code == 409


def test_login_success_and_me(client):
    headers = login_headers(client)
    res = client.get("/api/auth/me", headers=headers)
    assert res.status_code == 200
    assert res.get_json()["user"]["email"] == "alice@example.com"


def test_login_wrong_password_and_unknown_user(client):
    register(client)
    assert client.post("/api/auth/login", json={"username": "alice", "password": "nope-nope"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "ghost", "password": PASSWORD}).status_code == 401


def test_protected_routes_need_valid_token(client):
    assert client.get("/api/auth/me").status_code == 401
    bad = {"Authorization": "Bearer garbage"}
    assert client.post("/api/scores", json={"score": 1}, headers=bad).status_code == 401
    assert client.get("/api/history", headers=bad).status_code == 401


def test_expired_token_rejected(repo):
    app = create_app(repo=repo, config={"SECRET_KEY": "s", "TOKEN_MAX_AGE": 1})
    client = app.test_client()
    headers = login_headers(client)
    import time

    time.sleep(2)
    assert client.get("/api/auth/me", headers=headers).status_code == 401


# ---------- scores ----------
def test_save_score_tracks_current_and_highest(client):
    headers = login_headers(client)
    assert client.post("/api/scores", json={"score": 7}, headers=headers).get_json()["highest_score"] == 7
    res = client.post("/api/scores", json={"score": 3}, headers=headers).get_json()
    assert res["current_score"] == 3
    assert res["highest_score"] == 7
    me = client.get("/api/scores/me", headers=headers).get_json()
    assert (me["current_score"], me["highest_score"], me["games_played"]) == (3, 7, 2)


@pytest.mark.parametrize("bad", [-1, 10001, "5", 1.5, None, True])
def test_save_score_rejects_invalid_values(client, bad):
    headers = login_headers(client)
    assert client.post("/api/scores", json={"score": bad}, headers=headers).status_code == 400


def test_new_user_scores_are_zero(client):
    headers = login_headers(client)
    me = client.get("/api/scores/me", headers=headers).get_json()
    assert (me["current_score"], me["highest_score"], me["games_played"]) == (0, 0, 0)


def test_leaderboard_is_ranked_and_limited(client):
    for name, score in [("alice", 5), ("bob", 12), ("carol", 8)]:
        headers = login_headers(client, name, f"{name}@example.com")
        client.post("/api/scores", json={"score": score}, headers=headers)
    board = client.get("/api/leaderboard").get_json()["leaderboard"]
    assert [(r["rank"], r["username"]) for r in board] == [(1, "bob"), (2, "carol"), (3, "alice")]
    assert len(client.get("/api/leaderboard?limit=2").get_json()["leaderboard"]) == 2


def test_leaderboard_hides_users_without_scores_and_is_public(client):
    register(client)
    assert client.get("/api/leaderboard").get_json() == {"leaderboard": []}


def test_history_newest_first_and_per_user(client):
    alice = login_headers(client)
    bob = login_headers(client, "bob", "bob@example.com")
    for s in (1, 2, 3):
        client.post("/api/scores", json={"score": s}, headers=alice)
    client.post("/api/scores", json={"score": 99}, headers=bob)
    rows = client.get("/api/history", headers=alice).get_json()["history"]
    assert [r["score"] for r in rows] == [3, 2, 1]
    assert len(client.get("/api/history?limit=2", headers=alice).get_json()["history"]) == 2
    assert [r["score"] for r in client.get("/api/history", headers=bob).get_json()["history"]] == [99]


def test_cors_headers_present(client):
    res = client.get("/health")
    assert res.headers["Access-Control-Allow-Origin"] == "*"
    preflight = client.options("/api/scores")
    assert preflight.status_code in (200, 204)
    assert "Authorization" in preflight.headers["Access-Control-Allow-Headers"]
