"""Таблица матча: разбор ответа FACEIT и эндпоинт /api/matches/{id}."""

import json
from pathlib import Path

from services.match_details import parse_scoreboard
from tests.test_api import anon_client, client  # noqa: F401  фикстуры

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "match_stats.json").read_text(encoding="utf-8"))


def test_parse_scoreboard_two_teams():
    board = parse_scoreboard(FIXTURE["match_stats"])
    assert board["map"] == "de_ancient"
    assert board["rounds"] == 20
    assert len(board["teams"]) == 2
    winners = [t for t in board["teams"] if t["win"]]
    assert len(winners) == 1 and winners[0]["score"] == 13
    for team in board["teams"]:
        assert len(team["players"]) == 5
        kills = [p["kills"] for p in team["players"]]
        assert kills == sorted(kills, reverse=True)
        assert all("adr" in p and "kd" in p for p in team["players"])


def test_parse_scoreboard_empty():
    assert parse_scoreboard({}) is None


def test_match_endpoint(client, monkeypatch):  # noqa: F811
    import app.main as api
    from services import stats_service

    board = parse_scoreboard(FIXTURE["match_stats"])
    monkeypatch.setattr(api, "get_scoreboard", lambda match_id: board)
    monkeypatch.setattr(stats_service, "get_player_match",
                        lambda nick, mid: {"match_id": mid, "finished_at": "2026-11-01T10:00:00+00:00", "win": True})
    r = client.get("/api/matches/1-abc?nickname=tester")
    assert r.status_code == 200
    body = r.json()
    assert len(body["teams"]) == 2
    assert body["player"]["nickname"] == "tester"
    assert body["finished_at"].startswith("2026-11-01")


def test_match_not_found(client, monkeypatch):  # noqa: F811
    import app.main as api
    from services.match_details import MatchNotFoundError

    def missing(match_id):
        raise MatchNotFoundError(match_id)

    monkeypatch.setattr(api, "get_scoreboard", missing)
    r = client.get("/api/matches/1-missing")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "match_not_found"
