"""Функции, которые ИИ-ассистент может вызвать сам (function calling).

Работают только с игроками, которые уже есть в базе: новый импорт с FACEIT
из ИИ не запускается. Ответы урезаны, чтобы не тратить токены.
"""

import json
from datetime import date

from services import stats_service as stats
from services.faceit_api import FaceitAPIError
from services.match_details import MatchNotFoundError, get_scoreboard

MAX_MATCHES = 20

STAT_FIELDS = (
    "matches", "rounds", "win_rate", "kd", "kr", "adr", "hs_percent",
    "entry_rate", "entry_win_rate", "first_kills_per_round",
    "clutch_1v1_win_rate", "clutch_1v2_win_rate", "utility_per_match",
    "utility_damage_per_match", "flash_success_rate", "sniper_kill_share",
)
MATCH_FIELDS = ("match_id", "map", "finished_at", "result", "player_score", "opponent_score",
                "kills", "deaths", "kd", "adr", "hs_percent", "entry_count", "entry_wins")
MAP_FIELDS = ("map", "matches", "win_rate", "kd", "adr")


def _pick(row, fields):
    return {k: row.get(k) for k in fields}


def _date(value):
    return date.fromisoformat(value) if value else None


def _filter(nickname, last_n=None, date_from=None, date_to=None, map_name=None):
    return stats.StatsFilter(nickname, _date(date_from), _date(date_to), last_n or None, map_name or None)


def get_player_stats(nickname, last_n=None, date_from=None, date_to=None, map=None):
    data = stats.get_stats(_filter(nickname, last_n, date_from, date_to, map))
    return _pick(data, STAT_FIELDS)


def get_map_stats(nickname, last_n=None, date_from=None, date_to=None):
    return [_pick(m, MAP_FIELDS) for m in stats.get_map_stats(_filter(nickname, last_n, date_from, date_to))]


def compare_periods(nickname, a_from=None, a_to=None, b_from=None, b_to=None, map=None):
    result = stats.compare_periods(
        _filter(nickname, None, a_from, a_to, map),
        _filter(nickname, None, b_from, b_to, map),
    )
    return [row for row in result["comparison"] if row["metric"] in STAT_FIELDS]


def get_recent_matches(nickname, last_n=10, map=None):
    last_n = max(1, min(int(last_n or 10), MAX_MATCHES))
    return [_pick(m, MATCH_FIELDS) for m in stats.get_matches(_filter(nickname, last_n, map_name=map))]


def get_match(match_id, nickname=None):
    board = get_scoreboard(match_id)
    if not nickname:
        return board
    teams = board.get("teams") or []
    me = [p for t in teams for p in (t.get("players") or [])
          if str(p.get("nickname", "")).lower() == nickname.lower()]
    return {"map": board.get("map"), "score": board.get("score"), "player": me[0] if me else None,
            "teams": teams}


def _params(props, required=()):
    return {"type": "object", "properties": props, "required": list(required)}


NICK = {"type": "string", "description": "Ник игрока на FACEIT"}
LAST_N = {"type": "integer", "description": "Последние N матчей"}
DATE = {"type": "string", "description": "Дата YYYY-MM-DD"}
MAP = {"type": "string", "description": "Карта, например de_mirage"}

TOOLS = {
    "get_player_stats": (
        get_player_stats,
        "Статистика игрока (K/D, ADR, HS, entry, клатчи, гранаты) с фильтром по матчам, датам и карте.",
        _params({"nickname": NICK, "last_n": LAST_N, "date_from": DATE, "date_to": DATE, "map": MAP},
                ["nickname"]),
    ),
    "get_map_stats": (
        get_map_stats,
        "Статистика игрока по каждой карте: матчи, win rate, K/D, ADR.",
        _params({"nickname": NICK, "last_n": LAST_N, "date_from": DATE, "date_to": DATE}, ["nickname"]),
    ),
    "compare_periods": (
        compare_periods,
        "Сравнить два периода одного игрока: A (обычно новый) против B (старый).",
        _params({"nickname": NICK, "a_from": DATE, "a_to": DATE, "b_from": DATE, "b_to": DATE, "map": MAP},
                ["nickname"]),
    ),
    "get_recent_matches": (
        get_recent_matches,
        f"Последние матчи игрока (до {MAX_MATCHES}) с результатом и личной статистикой.",
        _params({"nickname": NICK, "last_n": LAST_N, "map": MAP}, ["nickname"]),
    ),
    "get_match": (
        get_match,
        "Подробности одного матча FACEIT: счёт и показатели игроков. match_id из get_recent_matches.",
        _params({"match_id": {"type": "string"}, "nickname": NICK}, ["match_id"]),
    ),
}


def tool_definitions():
    return [
        {"type": "function", "name": name, "description": desc, "parameters": params}
        for name, (_, desc, params) in TOOLS.items()
    ]


def run_tool(name, arguments):
    """Вызов функции по имени. Ошибки возвращаются ИИ текстом, а не исключением."""

    if name not in TOOLS:
        return json.dumps({"error": f"нет функции {name}"}, ensure_ascii=False)
    try:
        args = json.loads(arguments or "{}")
        result = TOOLS[name][0](**args)
    except stats.PlayerNotInDatabaseError as error:
        result = {"error": f"игрока {error} нет в базе сайта"}
    except MatchNotFoundError as error:
        result = {"error": f"матч {error} не найден"}
    except (FaceitAPIError, TypeError, ValueError) as error:
        result = {"error": str(error)}
    return json.dumps(result, ensure_ascii=False, default=str)
