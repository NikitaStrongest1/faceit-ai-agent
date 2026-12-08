"""IP за прокси хостинга, защита FACEIT API от тяжёлых загрузок, таймаут и лимиты OpenAI."""

import threading
import time
from types import SimpleNamespace

import openai
import pytest

import app.main as api
from services import ai_analysis, ai_tools, stats_service
from services.ai_analysis import AIUnavailableError
from tests.test_api import PROFILE, anon_client, client, signup  # noqa: F401 (фикстуры)


# ---------- IP клиента ----------

def _request(xff=None, host="10.0.0.1", cf=None):
    headers = {"x-forwarded-for": xff} if xff else {}
    if cf:
        headers["cf-connecting-ip"] = cf
    return SimpleNamespace(headers=headers, client=SimpleNamespace(host=host))


def test_client_ip_ignores_forwarded_header_by_default(monkeypatch):
    monkeypatch.setattr(api, "TRUSTED_PROXY_HOPS", 0)
    assert api._client_ip(_request("1.2.3.4")) == "10.0.0.1"


def test_client_ip_behind_proxy_takes_address_added_by_proxy(monkeypatch):
    monkeypatch.setattr(api, "TRUSTED_PROXY_HOPS", 1)
    # клиент подставил поддельный адрес слева, прокси дописал настоящий справа
    assert api._client_ip(_request("6.6.6.6, 1.2.3.4")) == "1.2.3.4"
    assert api._client_ip(_request("1.2.3.4")) == "1.2.3.4"
    assert api._client_ip(_request(None)) == "10.0.0.1"


def test_client_ip_prefers_hosting_header_behind_proxy(monkeypatch):
    monkeypatch.setattr(api, "TRUSTED_PROXY_HOPS", 1)
    # Render: X-Forwarded-For кончается адресом внутреннего прокси, настоящий IP в cf-connecting-ip
    assert api._client_ip(_request("6.6.6.6, 1.2.3.4, 10.1.1.1", cf="1.2.3.4")) == "1.2.3.4"
    monkeypatch.setattr(api, "TRUSTED_PROXY_HOPS", 0)
    # без прокси заголовок может подделать кто угодно, он игнорируется
    assert api._client_ip(_request(None, cf="1.2.3.4")) == "10.0.0.1"


def test_security_headers(anon_client, monkeypatch):
    monkeypatch.setenv("COOKIE_SECURE", "1")
    response = anon_client.get("/login")
    csp = response.headers["content-security-policy"]
    assert "script-src 'self'" in csp and "frame-ancestors 'none'" in csp
    assert "max-age" in response.headers["strict-transport-security"]
    assert response.headers["x-frame-options"] == "DENY"


def test_cross_site_post_without_origin_is_rejected(client):
    response = client.post("/api/auth/logout-all", headers={"Sec-Fetch-Site": "cross-site"})
    assert response.status_code == 403
    assert client.post("/api/auth/logout-all", headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200


def test_match_id_is_validated_before_faceit_call(client, monkeypatch):
    from services import match_details
    called = []
    monkeypatch.setattr(match_details, "get_match_stats", lambda *a, **k: called.append(a))
    assert client.get("/api/matches/..").status_code == 404
    assert client.get("/api/matches/a%20b").status_code == 404
    assert not called


def test_register_limit_is_per_real_ip_behind_proxy(anon_client, monkeypatch):
    monkeypatch.setattr(api, "TRUSTED_PROXY_HOPS", 1)

    def register(i, ip):
        return anon_client.post("/api/auth/register", headers={"X-Forwarded-For": ip},
                                json={"username": f"user{ip[-1]}_{i}", "password": "s3cret-pass"})

    assert [register(i, "1.1.1.1").status_code for i in range(6)][-1] == 429
    # другой посетитель за тем же прокси не заблокирован
    assert register(0, "2.2.2.2").status_code == 201


# ---------- загрузка новых игроков ----------

@pytest.fixture
def new_players(client, monkeypatch):
    """Игроки появляются в базе только после sync_player; считаем вызовы sync."""

    synced, calls = set(), []

    def profile(nickname):
        if nickname.startswith("new") and nickname not in synced:
            raise stats_service.PlayerNotInDatabaseError(nickname)
        return dict(PROFILE, nickname=nickname)

    def fake_sync(nickname, **kwargs):
        calls.append((nickname, kwargs))
        time.sleep(0.05)
        synced.add(nickname)
        return {"player_db_id": 1, "imported": 5}

    monkeypatch.setattr(stats_service, "get_player_profile", profile)
    monkeypatch.setattr(api, "sync_player", fake_sync)
    client.sync_calls = calls
    return client


def test_new_player_loads_are_limited_per_user(new_players, monkeypatch):
    monkeypatch.setattr(api, "NEW_PLAYERS_PER_USER_HOUR", 2)
    codes = [new_players.get(f"/api/players/new{i}").status_code for i in range(3)]
    assert codes == [200, 200, 429]
    # уже загруженный игрок открывается без лимита и без FACEIT
    assert new_players.get("/api/players/new0").status_code == 200
    assert len(new_players.sync_calls) == 2


def test_new_player_loads_have_site_wide_limit(new_players, monkeypatch):
    monkeypatch.setattr(api, "NEW_PLAYERS_PER_HOUR", 1)
    assert new_players.get("/api/players/new1").status_code == 200
    r = new_players.get("/api/players/new2")
    assert r.status_code == 429
    assert "слишком много новых игроков" in r.json()["error"]["message"]


def test_parallel_requests_load_player_once(new_players):
    codes = []
    threads = [threading.Thread(target=lambda: codes.append(
        new_players.get("/api/players/newbie").status_code)) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert codes == [200] * 4
    assert [c[0] for c in new_players.sync_calls] == ["newbie"]


# ---------- кнопка «Обновить» и полная история ----------

@pytest.fixture
def sync_calls(client, monkeypatch):
    calls = []

    def fake_sync(nickname, **kwargs):
        calls.append(kwargs)
        return {"player_db_id": 1, "imported": 0}

    monkeypatch.setattr(api, "sync_player", fake_sync)
    return calls


def test_force_sync_still_keeps_short_pause(client, sync_calls):
    assert client.post("/api/players/tester/sync?force=true").status_code == 200
    assert sync_calls[-1] == {"max_matches": api.AUTO_SYNC_MATCHES,
                              "min_interval_minutes": api.SYNC_MIN_INTERVAL_MINUTES}
    assert "force" not in sync_calls[-1]


def test_full_sync_only_for_own_nickname(client, sync_calls):
    r = client.post("/api/players/someone/sync?full=true")
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "full_sync_forbidden"
    assert sync_calls == []

    assert client.patch("/api/me", json={"faceit_nickname": "Tester"}).status_code == 200
    assert client.post("/api/players/tester/sync?full=true").status_code == 200
    assert sync_calls[-1]["max_matches"] is None


def test_full_sync_limited_per_day(client, sync_calls):
    client.patch("/api/me", json={"faceit_nickname": "tester"})
    codes = [client.post("/api/players/tester/sync?full=true").status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_sync_rejected_while_same_player_is_loading(client, sync_calls):
    lock = api._player_lock("Tester")
    lock.acquire()
    try:
        r = client.post("/api/players/tester/sync")
    finally:
        lock.release()
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "sync_in_progress"
    assert sync_calls == []


# ---------- OpenAI ----------

class FakeResponses:
    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []

    def create(self, **kwargs):
        self.requests.append(kwargs)
        return self.replies.pop(0)


def _reply(text="", calls=0, status="completed"):
    output = [SimpleNamespace(type="function_call", call_id=f"c{i}", name="get_player_stats",
                              arguments="{}") for i in range(calls)]
    return SimpleNamespace(output=output, output_text=text, status=status)


@pytest.fixture
def fake_openai(monkeypatch):
    state = {}

    def factory(replies):
        responses = FakeResponses(replies)

        def make_client(**kwargs):
            state["client_kwargs"] = kwargs
            return SimpleNamespace(responses=responses)

        monkeypatch.setattr(openai, "OpenAI", make_client)
        state["responses"] = responses
        return state

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(ai_tools, "run_tool", lambda name, args: "{}")
    return factory


def test_openai_has_timeout_and_output_limit(fake_openai):
    state = fake_openai([_reply('{"verdict": "ok"}')])
    assert ai_analysis._call_openai("m", "prompt") == '{"verdict": "ok"}'
    assert state["client_kwargs"]["timeout"] == ai_analysis.OPENAI_TIMEOUT_SECONDS
    assert state["client_kwargs"]["max_retries"] == 1
    assert state["responses"].requests[0]["max_output_tokens"] == ai_analysis.MAX_OUTPUT_TOKENS


def test_last_tool_round_forbids_more_function_calls(fake_openai):
    rounds = ai_analysis.MAX_TOOL_ROUNDS
    state = fake_openai([_reply(calls=1)] * rounds + [_reply('{"verdict": "done"}')])
    assert ai_analysis._call_openai("m", "prompt", tools=True) == '{"verdict": "done"}'
    requests = state["responses"].requests
    assert len(requests) == rounds + 1
    assert "tool_choice" not in requests[0]
    assert requests[-1]["tool_choice"] == "none"


@pytest.mark.parametrize("reply, message", [
    (_reply("", status="incomplete"), "обрезан"),
    (_reply(""), "не вернул ответ"),
])
def test_cut_or_empty_answer_is_a_clear_error(fake_openai, reply, message):
    fake_openai([reply])
    with pytest.raises(AIUnavailableError, match=message):
        ai_analysis._call_openai("m", "prompt")
