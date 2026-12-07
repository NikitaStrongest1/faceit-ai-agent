"""Цели, дневник тренировок и нормы уровня: расчёты и API (база и FACEIT подменены)."""

from datetime import date, datetime, timedelta, timezone

import pytest

import app.main as api
from services import level_norms, progress
from services import stats_service
from services.stats_service import aggregate_rows, compute_metrics
from tests.test_api import anon_client, signup  # noqa: F401  (фикстура)

TODAY = datetime.now(timezone.utc).date()


def row(days_ago, kills=20, deaths=20, rounds=22, won=True, **extra):
    """Строка матча как из get_match_rows."""

    base = {
        "finished_at": datetime.combine(TODAY - timedelta(days=days_ago), datetime.min.time(),
                                        tzinfo=timezone.utc) + timedelta(hours=12),
        "map_name": "de_mirage", "rounds_played": rounds, "damage": kills * 90, "adr": kills * 90 / rounds,
        "won": won, "kills": kills, "deaths": deaths, "assists": 4, "hs_kills": kills // 2, "mvps": 2,
        "double_kills": 2, "triple_kills": 0, "quadro_kills": 0, "penta_kills": 0,
        "first_kills": 3, "entry_count": 5, "entry_wins": 3,
        "one_v_one_count": 1, "one_v_one_wins": 0, "one_v_two_count": 0, "one_v_two_wins": 0,
        "clutch_kills": 0, "utility_count": 8, "utility_damage": 100, "utility_successes": 2,
        "utility_enemies": 3, "flash_count": 5, "flash_successes": 2, "enemies_flashed": 4,
        "sniper_kills": 0, "pistol_kills": 2, "knife_kills": 0, "zeus_kills": 0,
    }
    base.update(extra)
    return base


# ---------- агрегаты ----------

def test_aggregate_rows_matches_sql_formula():
    rows = [row(1, kills=30, deaths=15), row(2, kills=10, deaths=25, won=False)]
    m = aggregate_rows(rows)
    assert m["matches"] == 2 and m["wins"] == 1 and m["losses"] == 1
    assert m["kd"] == round(40 / 40, 2)
    assert m["adr"] == round((30 + 10) * 90 / 44, 2)
    assert m["hs_percent"] == 50.0
    # то же, что compute_metrics по суммам
    sums = {"matches": 2, "rounds": 44, "wins": 1, "losses": 1, "damage_rounds": 2, "avg_adr": None,
            **{c: sum(r[c] for r in rows) for c in stats_service.SUM_COLUMNS}}
    expected = compute_metrics(sums)
    for key in ("kd", "kr", "adr", "entry_win_rate", "utility_damage_per_match", "flash_success_rate"):
        assert m[key] == expected[key], key


def test_aggregate_rows_empty_values():
    m = aggregate_rows([row(1, one_v_one_count=None, one_v_one_wins=None)])
    assert m["clutch_1v1_win_rate"] is None


# ---------- цели ----------

def test_weekly_buckets():
    rows = [row(0), row(1), row(8), row(200)]
    weeks = progress.weekly(rows, weeks=4)
    assert len(weeks) == 4
    assert sum(w["matches"] for w in weeks) == 3  # матч 200 дней назад не попал
    assert weeks[-1]["week"] == progress.week_start(TODAY).isoformat()
    empty = [w for w in weeks if not w["matches"]]
    assert all(w["metrics"] is None for w in empty)


def test_goal_progress_halfway_and_reached():
    rows = [row(i, kills=22, deaths=20) for i in range(20)]  # K/D 1.1
    goal = {"id": 1, "metric": "kd", "target": 1.2, "start_value": 1.0, "direction": "up",
            "created_at": datetime.now(timezone.utc)}
    g = progress.goal_progress(goal, rows)
    assert g["current"] == 1.1
    assert g["progress"] == 50.0
    assert g["reached"] is False
    assert len(g["weeks"]) == progress.GOAL_WEEKS and g["weeks"][-1]["after_start"]

    g = progress.goal_progress(dict(goal, target=1.05), rows)
    assert g["reached"] is True and g["progress"] == 100.0
    # хуже старта — прогресс не уходит в минус
    g = progress.goal_progress(dict(goal, start_value=1.15), rows)
    assert g["progress"] == 0.0


def test_goal_current_uses_metric_window():
    old = [row(i + 30, one_v_one_count=2, one_v_one_wins=2) for i in range(30)]
    new = [row(i, one_v_one_count=2, one_v_one_wins=0) for i in range(20)]
    # клатчи считаются по 50 матчам, K/D по 20
    assert progress.current_value("clutch_1v1_win_rate", new + old) == 60.0
    assert progress.current_value("kd", new + old) == 1.0


@pytest.mark.parametrize("metric, target, ok", [
    ("kd", 1.2, True), ("kd", 50, False), ("clutch_1v1_win_rate", 40, True),
    ("clutch_1v1_win_rate", 140, False), ("password", 1, False), ("adr", None, False),
])
def test_validate_goal(metric, target, ok):
    assert (progress.validate_goal(metric, target) is None) == ok


# ---------- дневник ----------

def test_change_kind_thresholds():
    assert progress.change_kind("kd", 1.0, 1.04) == "same"
    assert progress.change_kind("kd", 1.0, 1.1) == "better"
    assert progress.change_kind("kd", 1.0, 0.9) == "worse"
    assert progress.change_kind("hs_percent", 50, 52) == "same"   # 2 п.п. — шум
    assert progress.change_kind("hs_percent", 50, 54) == "better"
    assert progress.change_kind("kd", None, 1.0) is None


def test_journal_effect_helped():
    before = [row(30 + i, kills=16, deaths=20) for i in range(25)]   # K/D 0.8
    after = [row(i, kills=24, deaths=20) for i in range(8)]          # K/D 1.2
    entries = [{"day": TODAY - timedelta(days=10), "activity": "dm", "minutes": 30},
               {"day": TODAY - timedelta(days=5), "activity": "dm", "minutes": 20}]
    effect = progress.journal_effect(entries, after + before)
    dm = effect["activities"][0]
    assert dm["activity"] == "dm" and dm["minutes"] == 50 and dm["sessions"] == 2
    assert dm["before_matches"] == progress.BEFORE_MATCHES
    assert dm["after_matches"] == 8
    kd = next(m for m in dm["metrics"] if m["metric"] == "kd")
    assert (kd["before"], kd["after"], kd["change"]) == (0.8, 1.2, "better")
    assert dm["verdict"] == "helped"
    assert effect["overall"]["verdict"] == "helped"


def test_journal_effect_too_early_and_no_before():
    rows = [row(i) for i in range(3)]
    entries = [{"day": TODAY - timedelta(days=5), "activity": "clutch", "minutes": 15}]
    assert progress.journal_effect(entries, rows)["activities"][0]["verdict"] == "no_before"
    rows += [row(10 + i) for i in range(10)]
    assert progress.journal_effect(entries, rows)["activities"][0]["verdict"] == "too_early"


def test_journal_ignores_old_entries():
    entries = [{"day": TODAY - timedelta(days=200), "activity": "dm", "minutes": 30}]
    effect = progress.journal_effect(entries, [row(1)])
    assert effect["activities"] == [] and effect["overall"] is None


def test_weekly_minutes():
    entries = [{"day": TODAY, "minutes": 30}, {"day": TODAY, "minutes": 15},
               {"day": TODAY - timedelta(days=400), "minutes": 99}]
    weeks = progress.weekly_minutes(entries, weeks=2)
    assert [w["minutes"] for w in weeks] == [0, 45]


def test_describe_for_ai():
    text = progress.describe_for_ai(
        goals=[{"metric": "clutch_1v1_win_rate", "target": 40, "current": 30, "start_value": 25,
                "progress": 33.3, "direction": "up"}],
        effect={"activities": [{"activity": "clutch", "minutes": 60, "since": "2026-11-01",
                                "verdict": "helped", "metrics": [
                                    {"metric": "clutch_1v1_win_rate", "before": 25, "after": 35}]}]},
        entries=[{"day": date(2026, 12, 1), "activity": "clutch", "minutes": 60}],
        norms={"skill_level": 8, "metrics": [{"metric": "adr", "value": 70, "norm": 80, "verdict": "below"}]},
    )
    assert "clutch_1v1_win_rate" in text and "40" in text
    assert "Клатчи" in text and "помогло" in text
    assert "ниже игроков своего уровня 8" in text.lower() and "adr 70" in text


# ---------- нормы уровня ----------

DETAILS = {"finished_at": 1764000000, "teams": {
    "faction1": {"roster": [{"player_id": "me", "game_skill_level": 8},
                            {"player_id": "a", "game_skill_level": 8}]},
    "faction2": {"roster": [{"player_id": "b", "game_skill_level": 9},
                            {"player_id": "c"}]},
}}
BOARD = {"rounds": 24, "teams": [
    {"win": True, "players": [{"player_id": "me", "kills": 20}, {"player_id": "a", "kills": 15, "adr": 80.0}]},
    {"win": False, "players": [{"player_id": "b", "kills": 18}, {"player_id": "c", "kills": 9}]},
]}


def test_roster_levels_and_sample_rows():
    assert level_norms.roster_levels(DETAILS) == {"me": 8, "a": 8, "b": 9}
    rows = level_norms.sample_rows("m1", DETAILS, BOARD, exclude_player_id="me")
    by_id = {r["faceit_player_id"]: r for r in rows}
    assert set(by_id) == {"a", "b"}  # себя и игрока без уровня не берём
    assert by_id["a"]["skill_level"] == 8 and by_id["a"]["win"] is True and by_id["a"]["kills"] == 15
    assert by_id["b"]["win"] is False and by_id["b"]["rounds_played"] == 24
    assert by_id["a"]["finished_at"].year >= 2025
    assert level_norms.sample_rows("m1", {}, BOARD) == []


def test_norms_from_rows_and_verdicts():
    rows = [dict(row(i, kills=22, deaths=20), faceit_player_id=f"p{i % 7}") for i in range(40)]
    me = aggregate_rows([row(i, kills=18, deaths=20) for i in range(10)])  # K/D 0.9
    norms = level_norms.norms_from_rows(rows, me, 8)
    assert norms["enough"] and norms["samples"] == 40 and norms["players"] == 7
    kd = next(m for m in norms["metrics"] if m["metric"] == "kd")
    assert kd["norm"] == 1.1 and kd["value"] == 0.9 and kd["verdict"] == "below"
    hs = next(m for m in norms["metrics"] if m["metric"] == "hs_percent")
    assert hs["verdict"] == "normal"  # 50% против 50% нормы

    few = level_norms.norms_from_rows(rows[:5], me, 8)
    assert not few["enough"] and all(m["norm"] is None for m in few["metrics"])


def test_norm_tolerance():
    assert level_norms._verdict("kd", 1.04, 1.0) == "normal"
    assert level_norms._verdict("kd", 1.06, 1.0) == "above"
    assert level_norms._verdict("hs_percent", 48.5, 50) == "normal"
    assert level_norms._verdict("hs_percent", 47, 50) == "below"


# ---------- API ----------

@pytest.fixture
def client(anon_client, monkeypatch):  # noqa: F811
    """Вошедший пользователь с ником FACEIT и 30 матчами в базе."""

    rows = [row(i, kills=22, deaths=20) for i in range(30)]
    monkeypatch.setattr(stats_service, "get_match_rows", lambda nickname, limit=600: list(rows))
    signup(anon_client, "goal_user")
    anon_client.patch("/api/me", json={"faceit_nickname": "tester"})
    anon_client.rows = rows
    return anon_client


def second_user(client):
    client.cookies.clear()
    signup(client, "other_user")


@pytest.mark.parametrize("method, path", [
    ("get", "/api/me/goals"), ("post", "/api/me/goals"), ("get", "/api/me/training"),
    ("post", "/api/me/training"), ("get", "/api/me/level-norms"), ("post", "/api/me/level-norms/refresh"),
    ("delete", "/api/me/goals/1"), ("delete", "/api/me/training/1"),
])
def test_guest_gets_401(anon_client, method, path):  # noqa: F811
    r = getattr(anon_client, method)(path)
    assert r.status_code == 401


def test_progress_page(client):
    r = client.get("/progress")
    assert r.status_code == 200 and "/static/js/progress.js" in r.text
    client.cookies.clear()
    assert client.get("/progress", follow_redirects=False).status_code == 303


def test_goal_flow(client):
    r = client.post("/api/me/goals", json={"metric": "kd", "target": 1.3})
    assert r.status_code == 201, r.text
    goal = r.json()
    assert goal["start_value"] == 1.1 and goal["current"] == 1.1 and goal["progress"] == 0.0
    assert len(goal["weeks"]) == progress.GOAL_WEEKS

    data = client.get("/api/me/goals").json()
    assert data["nickname"] == "tester" and len(data["goals"]) == 1
    assert data["current"]["kd"] == 1.1 and any(m["metric"] == "kd" for m in data["metrics"])

    # новая планка ниже текущего значения — цель сразу достигнута и это сохраняется
    r = client.patch(f"/api/me/goals/{goal['id']}", json={"target": 1.05})
    assert r.json()["reached"] is True
    data = client.get("/api/me/goals").json()
    assert data["goals"][0]["achieved_at"]

    assert client.patch(f"/api/me/goals/{goal['id']}", json={"archived": True}).status_code == 200
    assert client.get("/api/me/goals").json()["goals"] == []
    assert len(client.get("/api/me/goals?archived=true").json()["goals"]) == 1

    assert client.delete(f"/api/me/goals/{goal['id']}").json() == {"ok": True}
    assert client.delete(f"/api/me/goals/{goal['id']}").status_code == 404


def test_goal_validation_and_limit(client):
    assert client.post("/api/me/goals", json={"metric": "kd", "target": 99}).status_code == 422
    assert client.post("/api/me/goals", json={"metric": "nope", "target": 1}).status_code == 422
    past = (TODAY - timedelta(days=2)).isoformat()
    assert client.post("/api/me/goals", json={"metric": "kd", "target": 1.2, "deadline": past}).status_code == 422
    for _ in range(progress.MAX_GOALS):
        assert client.post("/api/me/goals", json={"metric": "adr", "target": 90}).status_code == 201
    r = client.post("/api/me/goals", json={"metric": "adr", "target": 90})
    assert r.status_code == 409 and r.json()["error"]["code"] == "too_many"


def test_goal_needs_nickname(client):
    client.patch("/api/me", json={"faceit_nickname": None})
    r = client.post("/api/me/goals", json={"metric": "kd", "target": 1.2})
    assert r.status_code == 409
    assert client.get("/api/me/goals").json()["nickname"] is None
    assert client.get("/api/me/level-norms").status_code == 409


def test_goals_are_private(client):
    goal = client.post("/api/me/goals", json={"metric": "kd", "target": 1.3}).json()
    second_user(client)
    assert client.get("/api/me/goals").json()["goals"] == []
    assert client.patch(f"/api/me/goals/{goal['id']}", json={"target": 2}).status_code == 404
    assert client.delete(f"/api/me/goals/{goal['id']}").status_code == 404
    assert goal["id"] in client.personal.goals


def test_training_flow(client):
    day = (TODAY - timedelta(days=3)).isoformat()
    r = client.post("/api/me/training", json={"day": day, "activity": "dm", "minutes": 30, "note": " HSDM "})
    assert r.status_code == 201, r.text
    entry = r.json()
    assert entry["note"] == "HSDM"

    data = client.get("/api/me/training").json()
    assert [e["id"] for e in data["entries"]] == [entry["id"]]
    assert data["effect"]["activities"][0]["activity"] == "dm"
    assert sum(w["minutes"] for w in data["weekly_minutes"]) == 30
    assert any(a["id"] == "nades" for a in data["activities"])

    assert client.delete(f"/api/me/training/{entry['id']}").json() == {"ok": True}
    assert client.get("/api/me/training").json()["entries"] == []


@pytest.mark.parametrize("body", [
    {"activity": "cheats", "minutes": 30},
    {"activity": "dm", "minutes": 1},
    {"activity": "dm", "minutes": 1000},
    {"activity": "dm", "minutes": 30, "day": "2099-01-01"},
    {"activity": "dm", "minutes": 30, "note": "x" * 301},
])
def test_training_validation(client, body):
    body = {"day": TODAY.isoformat(), **body}
    assert client.post("/api/me/training", json=body).status_code == 422


def test_training_is_private(client):
    entry = client.post("/api/me/training", json={"day": TODAY.isoformat(), "activity": "dm",
                                                   "minutes": 30}).json()
    second_user(client)
    assert client.get("/api/me/training").json()["entries"] == []
    assert client.delete(f"/api/me/training/{entry['id']}").status_code == 404


def test_level_norms_api(client, monkeypatch):
    level_rows = [dict(row(i, kills=24, deaths=20), faceit_player_id=f"p{i}") for i in range(40)]
    seen = {}

    def load(level, exclude=None, **kw):
        seen["load"] = (level, exclude)
        return level_rows

    monkeypatch.setattr(level_norms, "load_level_rows", load)
    monkeypatch.setattr(level_norms, "pending_matches", lambda nick, **kw: [("m1", None)] * 3)
    d = client.get("/api/me/level-norms").json()
    assert seen["load"][0] == 10  # уровень из профиля
    assert d["enough"] and d["skill_level"] == 10 and d["pending_matches"] == 3
    kd = next(m for m in d["metrics"] if m["metric"] == "kd")
    assert kd["norm"] == 1.2 and kd["value"] == 1.1 and kd["verdict"] == "below"


def test_level_norms_refresh_limits(client, monkeypatch):
    calls = []
    monkeypatch.setattr(level_norms, "refresh_samples",
                        lambda nick, pid, **kw: calls.append((nick, pid)) or {"matches": 2, "samples_added": 18})
    r = client.post("/api/me/level-norms/refresh")
    assert r.status_code == 200 and r.json()["refreshed"]["samples_added"] == 18
    assert calls[0][0] == "tester"
    for _ in range(api.NORMS_REFRESH_PER_USER_DAY - 1):
        assert client.post("/api/me/level-norms/refresh").status_code == 200
    r = client.post("/api/me/level-norms/refresh")
    assert r.status_code == 429
    assert len(calls) == api.NORMS_REFRESH_PER_USER_DAY


def test_ai_gets_personal_context_for_own_nick(client, monkeypatch):
    seen = []

    def fake_advice(stats, insights, maps, question, use_cache, language="ru", context=None, **kw):
        seen.append(context.get("personal"))
        return {"model": "t", "cached": False, "created_at": None, "advice": "ok", "report": None}

    monkeypatch.setattr(api, "get_ai_advice", fake_advice)
    client.post("/api/me/goals", json={"metric": "kd", "target": 1.3})
    client.post("/api/me/training", json={"day": TODAY.isoformat(), "activity": "clutch", "minutes": 40})
    assert client.post("/api/players/tester/ai-advice", json={}).status_code == 200
    assert "Цель: kd" in seen[0] and "Клатчи 40 мин" in seen[0]
    # чужой ник — личные данные в промпт не идут
    assert client.post("/api/players/someone_else/ai-advice", json={}).status_code == 200
    assert seen[1] is None


def test_prompt_contains_personal_block():
    from services.ai_analysis import build_prompt
    stats = {"filter": {"nickname": "x"}}
    with_block = build_prompt(stats, {}, [], None, "ru", {"personal": "- Цель: kd не ниже 1.3"})
    assert "Цели, дневник тренировок и нормы уровня" in with_block and "kd не ниже 1.3" in with_block
    assert "Цели, дневник тренировок" not in build_prompt(stats, {}, [], None, "ru", {})
