"""Регистрация, вход, сессии, личные разборы и сохранённые игроки (база подменена)."""

import pytest

import app.main as api
from services import security
from services.rate_limit import RateLimitExceeded, RateLimiter
from tests.test_api import anon_client, signup  # noqa: F401  (фикстура)


@pytest.fixture
def client(anon_client):  # noqa: F811
    """Здесь тесты начинают гостем и сами регистрируются."""

    return anon_client


def fake_advice(stats, insights, maps, question, use_cache, language="ru", context=None, **kw):
    fake_advice.calls.append(kw)
    return {"model": "test", "cached": False, "created_at": None,
            "advice": f"ok: {question}", "report": {"score": 7, "verdict": "ok"}}


@pytest.fixture
def ai(monkeypatch):
    fake_advice.calls = []
    monkeypatch.setattr(api, "get_ai_advice", fake_advice)
    return fake_advice


# ---------- пароли ----------

def test_password_hash_roundtrip():
    h = security.hash_password("s3cret-pass")
    assert h.startswith("scrypt$") and "s3cret-pass" not in h
    assert security.verify_password("s3cret-pass", h)
    assert not security.verify_password("s3cret-pasS", h)
    assert security.hash_password("s3cret-pass") != h  # соль разная
    assert not security.verify_password("x", "garbage")


@pytest.mark.parametrize("username, password", [
    ("ab", "s3cret-pass"), ("bad name", "s3cret-pass"), ("юзер", "s3cret-pass"),
    ("player1", "short"), ("player1", "player1"), ("player1", "aaaaaaaaaa"),
])
def test_register_validation(client, username, password):
    r = client.post("/api/auth/register", json={"username": username, "password": password})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation"


# ---------- регистрация и вход ----------

def test_register_sets_httponly_cookie(client):
    r = client.post("/api/auth/register", json={"username": "Player1", "password": "s3cret-pass"})
    assert r.status_code == 201
    cookie = r.headers["set-cookie"].lower()
    assert "fa_session=" in cookie and "httponly" in cookie and "samesite=lax" in cookie
    me = client.get("/api/auth/me").json()
    assert me["user"]["username"] == "Player1"
    assert "password_hash" not in me["user"]
    # в базе только хэш токена
    token = client.cookies.get("fa_session")
    assert token not in client.store.sessions and security.token_hash(token) in client.store.sessions


def test_username_taken_case_insensitive(client):
    signup(client, "Player1")
    client.cookies.clear()
    r = client.post("/api/auth/register", json={"username": "player1", "password": "an0ther-pass"})
    assert r.status_code == 409


def test_login_logout(client):
    signup(client)
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").json()["user"] is None

    bad = client.post("/api/auth/login", json={"username": "player1", "password": "wrong-pass"})
    assert bad.status_code == 401
    unknown = client.post("/api/auth/login", json={"username": "nobody", "password": "wrong-pass"})
    assert unknown.json()["error"] == bad.json()["error"]  # не выдаём, есть ли логин

    ok = client.post("/api/auth/login", json={"username": "PLAYER1", "password": "s3cret-pass"})
    assert ok.status_code == 200
    assert client.get("/api/auth/me").json()["user"]["username"] == "player1"


def test_login_bruteforce_limited(client):
    signup(client)
    codes = [client.post("/api/auth/login", json={"username": "player1", "password": f"wrong-{i}"}).status_code
             for i in range(12)]
    assert codes[:10] == [401] * 10
    assert codes[-1] == 429


def test_invalid_session_cookie(client):
    client.cookies.set("fa_session", "forged")
    assert client.get("/api/auth/me").json()["user"] is None
    assert client.get("/api/me").status_code == 401


def test_change_password_logs_out_other_sessions(client):
    signup(client)
    other = security.token_hash("other-device")
    client.store.create_session(1, other, 30)
    r = client.post("/api/auth/password", json={"current_password": "nope-nope", "new_password": "n3w-password"})
    assert r.status_code == 403
    r = client.post("/api/auth/password", json={"current_password": "s3cret-pass", "new_password": "n3w-password"})
    assert r.status_code == 200
    assert other not in client.store.sessions
    assert client.get("/api/auth/me").json()["user"]  # текущая сессия жива
    client.post("/api/auth/logout")
    assert client.post("/api/auth/login", json={"username": "player1", "password": "n3w-password"}).status_code == 200


def test_delete_account(client):
    signup(client)
    assert client.post("/api/me/delete", json={"password": "wrong-pass"}).status_code == 403
    assert client.post("/api/me/delete", json={"password": "s3cret-pass"}).status_code == 200
    assert client.store.users == {}
    assert client.get("/api/auth/me").json()["user"] is None


def test_foreign_origin_rejected(client):
    r = client.post("/api/auth/register", json={"username": "player1", "password": "s3cret-pass"},
                    headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    r = client.post("/api/auth/register", json={"username": "player1", "password": "s3cret-pass"},
                    headers={"Origin": "http://testserver"})
    assert r.status_code == 201


def test_security_headers(client):
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"


# ---------- личные ИИ-разборы ----------

def test_ai_requires_login(client, ai):
    r = client.post("/api/players/tester/ai-advice", json={"question": "Как поднять K/D?"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "auth_required"
    assert ai.calls == []


def test_reports_are_private(client, ai):
    signup(client, "alice")
    r = client.post("/api/players/tester/ai-advice",
                    json={"question": "Как поднять K/D?", "ui_filter": {"last_n": "50", "evil": "x"}})
    assert r.status_code == 200
    report_id = r.json()["report_id"]
    assert ai.calls[-1]["user_id"] == 1  # кэш ИИ привязан к пользователю

    mine = client.get(f"/api/me/reports/{report_id}").json()
    assert mine["question"] == "Как поднять K/D?"
    assert mine["filter"] == {"last_n": "50"}
    assert [x["id"] for x in client.get("/api/me/reports").json()] == [report_id]

    client.post("/api/auth/logout")
    signup(client, "bob")
    assert client.get("/api/me/reports").json() == []
    assert client.get(f"/api/me/reports/{report_id}").status_code == 404
    assert client.delete(f"/api/me/reports/{report_id}").status_code == 404
    assert client.patch(f"/api/me/reports/{report_id}", json={"done": [1]}).status_code == 404


def test_report_plan_and_delete(client, ai):
    signup(client)
    rid = client.post("/api/players/tester/ai-advice", json={}).json()["report_id"]
    assert client.patch(f"/api/me/reports/{rid}", json={"done": [2, 0, 2, 99]}).json()["done"] == [0, 2]
    assert client.get(f"/api/me/reports/{rid}").json()["done"] == [0, 2]
    assert client.delete(f"/api/me/reports/{rid}").status_code == 200
    assert client.get(f"/api/me/reports/{rid}").status_code == 404


def test_fallback_report_and_import(client):
    signup(client)
    r = client.post("/api/me/reports", json={"nickname": "tester", "error": "ключ истёк",
                                             "insights": {"weaknesses": []}, "filter": {"days": "30"}})
    assert r.status_code == 201
    old = [{"nickname": "tester", "question": f"q{i}", "advice": "**7/10**", "created": "2026-12-01T10:00:00Z"}
           for i in range(3)] + [{"nickname": "bad nick!", "advice": "x"}]
    r = client.post("/api/me/reports/import", json={"reports": old})
    assert r.json()["imported"] == 3
    assert len(client.get("/api/me/reports").json()) == 4


# ---------- сохранённые игроки и профиль ----------

def test_saved_players(client):
    assert client.put("/api/me/players/s1mple").status_code == 401
    signup(client)
    assert client.put("/api/me/players/s1mple").status_code == 200
    assert client.put("/api/me/players/S1MPLE").status_code == 200
    assert client.put("/api/me/players/bad%20nick").status_code == 422
    assert [p["nickname"] for p in client.get("/api/me/players").json()] == ["s1mple"]
    client.delete("/api/me/players/S1mple")
    assert client.get("/api/me/players").json() == []


def test_profile_update(client):
    signup(client)
    r = client.patch("/api/me", json={"faceit_nickname": "yan_toplec"})
    assert r.json()["user"]["faceit_nickname"] == "yan_toplec"
    me = client.get("/api/me").json()
    assert me["user"]["faceit_nickname"] == "yan_toplec"
    assert me["ai"]["daily_limit"] == api.AI_PER_DAY


# ---------- лимиты ----------

def test_rate_limiter_window():
    rl = RateLimiter()
    for _ in range(3):
        rl.hit("k", 3, 60)
    with pytest.raises(RateLimitExceeded) as e:
        rl.hit("k", 3, 60)
    assert e.value.retry_after >= 1
    rl.hit("other", 3, 60)


def test_ai_per_minute_limit(client, ai):
    signup(client)
    codes = [client.post("/api/players/tester/ai-advice", json={}).status_code
             for _ in range(api.AI_PER_MINUTE + 1)]
    assert codes[-1] == 429 and set(codes[:-1]) == {200}


def test_ai_daily_limit(client, ai, monkeypatch):
    signup(client)
    monkeypatch.setattr(api, "AI_PER_DAY", 2)
    client.store.ai_log += [(1, "ai"), (1, "ai"), (1, "cache")]
    r = client.post("/api/players/tester/ai-advice", json={})
    assert r.status_code == 429
    assert "Дневной лимит" in r.json()["error"]["message"]
    assert r.headers["retry-after"]


def test_sync_rate_limit(client):
    signup(client)
    codes = [client.post("/api/players/tester/sync").status_code for _ in range(7)]
    assert codes[-1] == 429
