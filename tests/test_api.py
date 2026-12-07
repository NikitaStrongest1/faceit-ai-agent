"""Эндпоинты через TestClient. База и FACEIT подменены, сеть не нужна."""

import pytest
from fastapi.testclient import TestClient

import app.main as api
from services import stats_service
from services.ai_analysis import AIUnavailableError
from services.faceit_api import FaceitRateLimitError
from services.faceit_import import PlayerNotFoundError
from services.rate_limit import limiter
from services.stats_service import compute_metrics
from services import level_norms
from tests.fake_accounts import FakeAccounts
from tests.fake_personal import FakePersonal
from tests.test_metrics_insights import sums

PROFILE = {"db_id": 1, "nickname": "tester", "skill_level": 10, "elo_history": []}


@pytest.fixture
def anon_client(monkeypatch):
    """Клиент без входа (гость). База и FACEIT подменены."""

    calls = {}

    def profile(nickname):
        if nickname == "ghost":
            raise stats_service.PlayerNotInDatabaseError(nickname)
        return dict(PROFILE, nickname=nickname)

    def get_stats(f):
        calls.setdefault("filters", []).append(f)
        return {"filter": f.describe(), **compute_metrics(sums())}

    monkeypatch.setattr(stats_service, "get_player_profile", profile)
    monkeypatch.setattr(stats_service, "get_stats", get_stats)
    monkeypatch.setattr(stats_service, "get_map_stats", lambda f: [
        {"map": "de_mirage", "matches": 6, "win_rate": 66.7, "kd": 1.2, "adr": 85},
        {"map": "de_nuke", "matches": 4, "win_rate": 25.0, "kd": 0.9, "adr": 70},
    ])
    monkeypatch.setattr(stats_service, "get_matches", lambda f: [])

    def fake_sync(nickname, **kwargs):
        if nickname == "ghost":
            raise PlayerNotFoundError(nickname)
        return {"player_db_id": 1, "imported": 0}

    monkeypatch.setattr(api, "sync_player", fake_sync)
    store = FakeAccounts()
    monkeypatch.setattr(api, "accounts", store)
    # цели, дневник и нормы уровня тоже без базы и без FACEIT
    personal_store = FakePersonal()
    monkeypatch.setattr(api, "personal", personal_store)
    monkeypatch.setattr(stats_service, "get_match_rows", lambda nickname, limit=600: [])
    monkeypatch.setattr(level_norms, "load_level_rows", lambda *a, **k: [])
    monkeypatch.setattr(level_norms, "pending_matches", lambda *a, **k: [])
    monkeypatch.setattr(level_norms, "refresh_samples", lambda *a, **k: {"matches": 0, "samples_added": 0})
    limiter.reset()
    test_client = TestClient(api.app)
    test_client.calls = calls
    test_client.store = store
    test_client.personal = personal_store
    return test_client


def signup(client, username="player1", password="s3cret-pass"):
    r = client.post("/api/auth/register", json={"username": username, "password": password})
    assert r.status_code == 201, r.text
    return r.json()["user"]


@pytest.fixture
def client(anon_client):
    """Клиент вошедшего пользователя: без входа сайт закрыт."""

    signup(anon_client, "tester_user")
    return anon_client


@pytest.mark.parametrize("path", [
    "/", "/player/tester", "/player/tester/matches", "/compare?a=one&b=two", "/ai?id=abc",
    "/nades", "/account", "/docs", "/openapi.json",
])
def test_guest_pages_redirect_to_login(anon_client, path):
    r = anon_client.get(path, follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"].startswith("/login?next=%2F")


@pytest.mark.parametrize("method, path", [
    ("GET", "/api/players"), ("GET", "/api/players/tester"), ("GET", "/api/players/tester/stats"),
    ("GET", "/api/compare?a=one&b=two"), ("GET", "/api/matches/1-abc"), ("GET", "/api/training/catalog"),
    ("GET", "/api/benchmarks/10"), ("POST", "/api/players/tester/sync"),
    ("POST", "/api/players/tester/ai-advice"), ("GET", "/api/me/reports"),
])
def test_guest_api_401(anon_client, method, path):
    r = anon_client.request(method, path)
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "auth_required"
    assert anon_client.calls == {}  # до статистики дело не дошло


@pytest.mark.parametrize("path", ["/login", "/api/health", "/api/auth/me", "/static/js/core.js", "/static/css/app.css"])
def test_public_paths(anon_client, path):
    assert anon_client.get(path).status_code == 200


def test_redirect_keeps_query(anon_client):
    r = anon_client.get("/player/tester/matches?last_n=20&map=de_nuke", follow_redirects=False)
    assert r.headers["location"] == "/login?next=%2Fplayer%2Ftester%2Fmatches%3Flast_n%3D20%26map%3Dde_nuke"


def test_forged_cookie_is_guest(anon_client):
    anon_client.cookies.set("fa_session", "forged")
    assert anon_client.get("/api/players").status_code == 401
    assert anon_client.get("/", follow_redirects=False).status_code == 303


def test_logout_closes_site(client):
    assert client.get("/api/players/tester").status_code == 200
    client.post("/api/auth/logout")
    assert client.get("/api/players/tester").status_code == 401


def test_stats_filters_are_passed(client):
    r = client.get("/api/players/tester/stats?from=2026-11-01&to=2026-11-30&last_n=30&map=de_mirage")
    assert r.status_code == 200
    body = r.json()
    assert body["filter"] == {"nickname": "tester", "from": "2026-11-01", "to": "2026-11-30",
                              "last_n": 30, "map": "de_mirage"}
    assert body["kd"] == compute_metrics(sums())["kd"]


def test_days_preset(client):
    r = client.get("/api/players/tester/stats?days=7")
    assert r.status_code == 200
    assert r.json()["filter"]["from"] is not None


def test_bad_period(client):
    r = client.get("/api/players/tester/stats?from=2026-12-01&to=2026-11-01")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "bad_request"


def test_unknown_player_404(client):
    r = client.get("/api/players/ghost/stats")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "player_not_found"


def test_rate_limit_429(client, monkeypatch):
    def limited(nickname, **kwargs):
        raise FaceitRateLimitError("429")

    monkeypatch.setattr(api, "sync_player", limited)
    r = client.post("/api/players/tester/sync")
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "faceit_rate_limit"


def test_compare(client):
    r = client.get("/api/compare?a=one&b=two&last_n=20")
    assert r.status_code == 200
    body = r.json()
    assert body["a"]["filter"]["nickname"] == "one"
    assert body["b"]["filter"]["nickname"] == "two"
    assert any(row["metric"] == "kd" for row in body["comparison"])
    assert body["common_maps"][0]["map"] == "de_mirage"


def test_compare_periods(client):
    r = client.get("/api/players/tester/compare-periods?a_from=2026-11-01&b_to=2026-10-31")
    assert r.status_code == 200
    filters = client.calls["filters"]
    assert filters[-2].date_from.isoformat() == "2026-11-01"
    assert filters[-1].date_to.isoformat() == "2026-10-31"


def test_insights(client):
    r = client.get("/api/players/tester/insights?last_n=50")
    assert r.status_code == 200
    body = r.json()
    assert body["enough_data"] is True
    assert len(body["weaknesses"]) == 3
    assert body["maps"]["pick"][0]["map"] == "de_mirage"


def test_ai_advice(client, monkeypatch):
    def fake_advice(stats, insights, maps, question, use_cache, language="ru", context=None, **kw):
        assert insights["enough_data"] is True
        return {"model": "test", "cached": False, "created_at": None, "advice": f"ok: {question}"}

    monkeypatch.setattr(api, "get_ai_advice", fake_advice)
    signup(client)
    r = client.post("/api/players/tester/ai-advice", json={"last_n": 20, "question": "какие карты?"})
    assert r.status_code == 200
    assert r.json()["advice"] == "ok: какие карты?"


def test_ai_unavailable_503(client, monkeypatch):
    def broken(*args, **kwargs):
        raise AIUnavailableError("нет ключа")

    monkeypatch.setattr(api, "get_ai_advice", broken)
    signup(client)
    r = client.post("/api/players/tester/ai-advice")
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "ai_unavailable"


def test_players_list(client, monkeypatch):
    monkeypatch.setattr(stats_service, "list_players", lambda limit: [
        {"nickname": "tester", "current_elo": 2000, "skill_level": 10, "matches_in_db": 50},
    ][:limit])
    r = client.get("/api/players?limit=5")
    assert r.status_code == 200
    assert r.json()[0]["nickname"] == "tester"


@pytest.mark.parametrize("path, script", [
    ("/", "index.js"),
    ("/player/tester", "player.js"),
    ("/player/tester/matches", "matches.js"),
    ("/player/tester/insights", "insights.js"),
    ("/player/tester/maps", "maps.js"),
    ("/player/tester/match/1-abc", "match.js"),
    ("/compare?a=one&b=two", "compare.js"),
    ("/ai?id=abc", "ai.js"),
    ("/nades", "nades.js"),
    ("/login", "login.js"),
    ("/account", "account.js"),
])
def test_site_pages(client, path, script):
    r = client.get(path)
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert f"/static/js/{script}" in r.text


def test_static_assets(client):
    for path in ("/static/css/app.css", "/static/js/core.js"):
        r = client.get(path)
        assert r.status_code == 200, path


def test_ai_advice_language(client, monkeypatch):
    seen = {}

    def fake_advice(stats, insights, maps, question, use_cache, language="ru", context=None, **kw):
        seen["language"] = language
        return {"model": "test", "cached": False, "created_at": None, "advice": "ok"}

    monkeypatch.setattr(api, "get_ai_advice", fake_advice)
    signup(client)
    r = client.post("/api/players/tester/ai-advice", json={"language": "en"})
    assert r.status_code == 200
    assert seen["language"] == "en"
    assert client.post("/api/players/tester/ai-advice", json={"language": "de"}).status_code == 422


def test_build_prompt_english():
    from services.ai_analysis import build_prompt

    stats = {"filter": {"nickname": "tester"}}
    assert build_prompt(stats, {}, [], language="en").startswith("Answer in English")
    assert not build_prompt(stats, {}, []).startswith("Answer in English")


def test_pages_bust_static_cache(client):
    r = client.get("/player/tester/insights")
    assert '/static/js/core.js?v=' in r.text
    assert '/static/css/app.css?v=' in r.text
    assert client.get("/static/js/core.js").headers["cache-control"] == "no-cache"
