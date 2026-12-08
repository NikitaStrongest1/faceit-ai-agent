"""Полная статистика одного матча (оба состава) из FACEIT Data API.

В базе хранится только строка выбранного игрока, поэтому таблицу всех
десяти игроков берём из /matches/{id}/stats. Ответ кэшируется в памяти:
статистика завершённого матча не меняется.
"""

import re
from collections import OrderedDict

from services.faceit_api import get_match_stats
from services.faceit_import import PLAYER_STAT_FIELDS, get_stat, to_int

CACHE_SIZE = 200
# id матча FACEIT вида 1-<uuid>: другое в адрес запроса к FACEIT не попадает
MATCH_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
_cache = OrderedDict()


class MatchNotFoundError(Exception):
    pass


def _ratio(a, b, digits=1, scale=100):
    if a is None or not b:
        return None
    return round(a * scale / b, digits)


def parse_scoreboard(match_stats):
    """Разбирает ответ /matches/{id}/stats в два состава с показателями."""

    rounds = (match_stats or {}).get("rounds") or []
    if not rounds:
        return None

    data = rounds[0]
    round_stats = data.get("round_stats", {})
    rounds_played = to_int(round_stats.get("Rounds"))

    teams = []
    for team in data.get("teams", []):
        ts = team.get("team_stats", {})
        players = []
        for p in team.get("players", []):
            raw = p.get("player_stats", {})
            s = {col: conv(get_stat(raw, *names)) for col, (conv, names) in PLAYER_STAT_FIELDS.items()}
            s["entry_win_rate"] = _ratio(s.get("entry_wins"), s.get("entry_count"))
            s["flash_success_rate"] = _ratio(s.get("flash_successes"), s.get("flash_count"))
            s["multikills"] = sum(s.get(k) or 0 for k in ("double_kills", "triple_kills",
                                                           "quadro_kills", "penta_kills"))
            players.append({"player_id": p.get("player_id"), "nickname": p.get("nickname"), **s})
        players.sort(key=lambda x: (x.get("kills") or 0, x.get("adr") or 0), reverse=True)

        win = str(ts.get("Team Win")) == "1" or (
            round_stats.get("Winner") is not None and round_stats.get("Winner") == team.get("team_id")
        )
        teams.append({
            "team_id": team.get("team_id"),
            "name": ts.get("Team"),
            "score": to_int(ts.get("Final Score")),
            "first_half": to_int(ts.get("First Half Score")),
            "second_half": to_int(ts.get("Second Half Score")),
            "overtime": to_int(ts.get("Overtime score")),
            "win": win,
            "players": players,
        })

    return {
        "match_id": match_stats.get("match_id") or data.get("match_id"),
        "map": round_stats.get("Map"),
        "region": round_stats.get("Region"),
        "rounds": rounds_played,
        "score": round_stats.get("Score"),
        "teams": teams,
    }


def get_scoreboard(match_id):
    if not isinstance(match_id, str) or not MATCH_ID_RE.match(match_id):
        raise MatchNotFoundError(match_id)
    if match_id in _cache:
        _cache.move_to_end(match_id)
        return _cache[match_id]

    parsed = parse_scoreboard(get_match_stats(match_id, raise_errors=True))
    if not parsed:
        raise MatchNotFoundError(match_id)

    _cache[match_id] = parsed
    if len(_cache) > CACHE_SIZE:
        _cache.popitem(last=False)
    return parsed
