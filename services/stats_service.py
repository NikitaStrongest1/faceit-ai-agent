"""Расчёт статистики игрока из своей базы с фильтрами.

Контракт для веб-API: все функции возвращают обычные dict/list,
готовые к превращению в JSON.
"""

from dataclasses import dataclass, replace
from datetime import date, datetime, time, timezone
from decimal import Decimal

from services.database import get_connection


class PlayerNotInDatabaseError(Exception):
    pass


@dataclass
class StatsFilter:
    nickname: str
    date_from: date | None = None
    date_to: date | None = None
    last_n: int | None = None
    map_name: str | None = None

    def describe(self):
        return {
            "nickname": self.nickname,
            "from": self.date_from.isoformat() if self.date_from else None,
            "to": self.date_to.isoformat() if self.date_to else None,
            "last_n": self.last_n,
            "map": self.map_name,
        }


# Суммы, которые считаются в SQL. Остальные показатели выводятся из них.
SUM_COLUMNS = [
    "kills", "deaths", "assists", "damage", "hs_kills", "mvps",
    "double_kills", "triple_kills", "quadro_kills", "penta_kills",
    "first_kills", "entry_count", "entry_wins",
    "one_v_one_count", "one_v_one_wins", "one_v_two_count", "one_v_two_wins",
    "clutch_kills",
    "utility_count", "utility_damage", "utility_successes", "utility_enemies",
    "flash_count", "flash_successes", "enemies_flashed",
    "sniper_kills", "pistol_kills", "knife_kills", "zeus_kills",
]

# Показатели, где меньше значит лучше (для сравнения игроков)
LOWER_IS_BETTER = {"deaths", "deaths_per_round", "losses"}

# Показатели, которые показываются в сравнении
COMPARE_METRICS = [
    "matches", "rounds", "wins", "losses", "win_rate",
    "kd", "kr", "adr", "hs_percent", "kills_per_match", "deaths_per_round",
    "assists_per_round", "mvps_per_match",
    "multikills_per_round", "entry_rate", "entry_win_rate", "first_kills_per_round",
    "clutch_1v1_win_rate", "clutch_1v2_win_rate",
    "utility_per_match", "utility_damage_per_match", "utility_success_rate",
    "flashes_per_match", "flash_success_rate", "enemies_flashed_per_match",
    "sniper_kills_per_round", "sniper_kill_share", "pistol_kills_per_round",
]


def _num(value):
    if isinstance(value, Decimal):
        return float(value)
    return value


def _ratio(a, b, digits=2, scale=1):
    if a is None or not b:
        return None
    return round(float(a) * scale / float(b), digits)


def _filtered_rows_cte(f: StatsFilter):
    """CTE `rows`: строки игрока с фильтрами периода, карты и last_n."""

    conditions = ["lower(p.nickname) = lower(%s)"]
    params = [f.nickname]

    if f.date_from:
        conditions.append("m.finished_at >= %s")
        params.append(datetime.combine(f.date_from, time.min, tzinfo=timezone.utc))
    if f.date_to:
        conditions.append("m.finished_at <= %s")
        params.append(datetime.combine(f.date_to, time.max, tzinfo=timezone.utc))
    if f.map_name:
        conditions.append("lower(m.map_name) = lower(%s)")
        params.append(f.map_name)

    limit = ""
    if f.last_n:
        limit = "LIMIT %s"
        params.append(int(f.last_n))

    cte = f"""
        WITH rows AS (
            SELECT s.*, m.map_name, m.finished_at, m.started_at, m.rounds_played,
                   m.team1_score, m.team2_score, m.faceit_match_id, m.winner
            FROM player_match_stats s
            JOIN matches m ON m.id = s.match_id
            JOIN players p ON p.id = s.player_id
            WHERE {" AND ".join(conditions)}
            ORDER BY m.finished_at DESC NULLS LAST
            {limit}
        )
    """
    return cte, params


def _win_expr():
    # win заполняется новым импортом; для старых строк считаем по winner
    return "COALESCE(win, winner = player_team_number::text)"


def compute_metrics(sums):
    """Выводит все показатели из сумм. Чистая функция, тестируется без БД."""

    s = {k: _num(v) for k, v in sums.items()}
    matches = s.get("matches") or 0
    rounds = s.get("rounds") or 0
    kills = s.get("kills") or 0

    adr = _ratio(s.get("damage"), rounds) if s.get("damage_rounds") == matches and rounds \
        else (round(s["avg_adr"], 2) if s.get("avg_adr") is not None else None)

    multikills = sum(s.get(k) or 0 for k in ("double_kills", "triple_kills",
                                              "quadro_kills", "penta_kills"))

    metrics = {
        "matches": matches,
        "rounds": rounds,
        "wins": s.get("wins") or 0,
        "losses": s.get("losses") or 0,
        "win_rate": _ratio(s.get("wins"), (s.get("wins") or 0) + (s.get("losses") or 0), 2, 100),
        "kills": kills,
        "deaths": s.get("deaths") or 0,
        "assists": s.get("assists") or 0,
        "kd": _ratio(kills, s.get("deaths")),
        "kr": _ratio(kills, rounds),
        "adr": adr,
        "hs_percent": _ratio(s.get("hs_kills"), kills, 2, 100),
        "kills_per_match": _ratio(kills, matches),
        "deaths_per_round": _ratio(s.get("deaths"), rounds),
        "assists_per_round": _ratio(s.get("assists"), rounds),
        "mvps": s.get("mvps"),
        "mvps_per_match": _ratio(s.get("mvps"), matches),
        "multikills": {
            "2k": s.get("double_kills"),
            "3k": s.get("triple_kills"),
            "4k": s.get("quadro_kills"),
            "5k": s.get("penta_kills"),
        },
        "multikills_per_round": _ratio(multikills, rounds, 3),
        "entry_count": s.get("entry_count"),
        "entry_wins": s.get("entry_wins"),
        "entry_rate": _ratio(s.get("entry_count"), rounds, 3),
        "entry_win_rate": _ratio(s.get("entry_wins"), s.get("entry_count"), 2, 100),
        "first_kills": s.get("first_kills"),
        "first_kills_per_round": _ratio(s.get("first_kills"), rounds, 3),
        "clutch_1v1": {
            "count": s.get("one_v_one_count"),
            "wins": s.get("one_v_one_wins"),
            "win_rate": _ratio(s.get("one_v_one_wins"), s.get("one_v_one_count"), 2, 100),
        },
        "clutch_1v2": {
            "count": s.get("one_v_two_count"),
            "wins": s.get("one_v_two_wins"),
            "win_rate": _ratio(s.get("one_v_two_wins"), s.get("one_v_two_count"), 2, 100),
        },
        "clutch_1v1_win_rate": _ratio(s.get("one_v_one_wins"), s.get("one_v_one_count"), 2, 100),
        "clutch_1v2_win_rate": _ratio(s.get("one_v_two_wins"), s.get("one_v_two_count"), 2, 100),
        "clutch_kills": s.get("clutch_kills"),
        "utility_count": s.get("utility_count"),
        "utility_damage": s.get("utility_damage"),
        "utility_successes": s.get("utility_successes"),
        "utility_enemies": s.get("utility_enemies"),
        "utility_per_round": _ratio(s.get("utility_count"), rounds, 3),
        "utility_damage_per_round": _ratio(s.get("utility_damage"), rounds),
        "utility_success_rate": _ratio(s.get("utility_successes"), s.get("utility_count"), 2, 100),
        "flash_count": s.get("flash_count"),
        "flash_successes": s.get("flash_successes"),
        "enemies_flashed": s.get("enemies_flashed"),
        "flashes_per_round": _ratio(s.get("flash_count"), rounds, 3),
        "flash_success_rate": _ratio(s.get("flash_successes"), s.get("flash_count"), 2, 100),
        "enemies_flashed_per_round": _ratio(s.get("enemies_flashed"), rounds, 3),
        # гранаты в среднем за матч: понятнее, чем доли за раунд
        "utility_per_match": _ratio(s.get("utility_count"), matches, 1),
        "utility_damage_per_match": _ratio(s.get("utility_damage"), matches, 1),
        "flashes_per_match": _ratio(s.get("flash_count"), matches, 1),
        "enemies_flashed_per_match": _ratio(s.get("enemies_flashed"), matches, 1),
        "sniper_kills": s.get("sniper_kills"),
        "pistol_kills": s.get("pistol_kills"),
        "knife_kills": s.get("knife_kills"),
        "zeus_kills": s.get("zeus_kills"),
        "sniper_kills_per_round": _ratio(s.get("sniper_kills"), rounds, 3),
        "sniper_kill_share": _ratio(s.get("sniper_kills"), kills, 2, 100),
        "pistol_kills_per_round": _ratio(s.get("pistol_kills"), rounds, 3),
        "first_match_at": s.get("first_match_at"),
        "last_match_at": s.get("last_match_at"),
    }

    if not rounds:
        # Без раундов показатели «на раунд» не считаются
        for key in list(metrics):
            if key.endswith("_per_round") or key in ("kr", "entry_rate"):
                metrics[key] = None

    return metrics


def _sums_select():
    parts = [f"SUM({col}) AS {col}" for col in SUM_COLUMNS]
    return ",\n".join(parts)


def _fetch_dicts(connection, query, params):
    cursor = connection.execute(query, params)
    names = [d.name for d in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def list_players(limit=50):
    """Игроки, которые уже есть в базе, для главной страницы сайта."""

    with get_connection() as connection:
        rows = _fetch_dicts(
            connection,
            """
            SELECT p.nickname, p.country, p.current_elo, p.skill_level, p.last_synced_at,
                   COUNT(s.id) AS matches_in_db
            FROM players p
            LEFT JOIN player_match_stats s ON s.player_id = p.id
            GROUP BY p.id
            HAVING COUNT(s.id) > 0
            ORDER BY p.last_synced_at DESC NULLS LAST, p.current_elo DESC NULLS LAST
            LIMIT %s;
            """,
            (limit,),
        )
    return rows


def get_player_profile(nickname):
    with get_connection() as connection:
        rows = _fetch_dicts(
            connection,
            """
            SELECT p.id, p.faceit_player_id, p.nickname, p.country, p.steam_id,
                   p.current_elo, p.skill_level, p.last_synced_at,
                   (SELECT count(*) FROM player_match_stats s WHERE s.player_id = p.id)
                       AS matches_in_db,
                   (SELECT min(m.finished_at) FROM player_match_stats s
                      JOIN matches m ON m.id = s.match_id WHERE s.player_id = p.id)
                       AS first_match_at,
                   (SELECT max(m.finished_at) FROM player_match_stats s
                      JOIN matches m ON m.id = s.match_id WHERE s.player_id = p.id)
                       AS last_match_at
            FROM players p
            WHERE lower(p.nickname) = lower(%s)
            ORDER BY p.updated_at DESC LIMIT 1;
            """,
            (nickname,),
        )
        if not rows:
            raise PlayerNotInDatabaseError(nickname)

        profile = rows[0]
        profile["elo_history"] = _fetch_dicts(
            connection,
            """
            SELECT elo, skill_level, recorded_at FROM elo_history
            WHERE player_id = %s ORDER BY recorded_at;
            """,
            (profile["id"],),
        )
        profile["db_id"] = profile.pop("id")
        return profile


def get_stats(f: StatsFilter):
    cte, params = _filtered_rows_cte(f)
    query = cte + f"""
        SELECT
            COUNT(*) AS matches,
            SUM(rounds_played) AS rounds,
            COUNT(*) FILTER (WHERE {_win_expr()}) AS wins,
            COUNT(*) FILTER (WHERE NOT {_win_expr()}) AS losses,
            COUNT(damage) FILTER (WHERE rounds_played IS NOT NULL) AS damage_rounds,
            AVG(adr) AS avg_adr,
            MIN(finished_at) AS first_match_at,
            MAX(finished_at) AS last_match_at,
            {_sums_select()}
        FROM rows;
    """

    with get_connection() as connection:
        sums = _fetch_dicts(connection, query, params)[0]

    if not sums["matches"]:
        # Отличаем «нет игрока» от «нет матчей по фильтру»
        get_player_profile(f.nickname)

    return {"filter": f.describe(), **compute_metrics(sums)}


def get_map_stats(f: StatsFilter):
    cte, params = _filtered_rows_cte(f)
    query = cte + f"""
        SELECT
            map_name,
            COUNT(*) AS matches,
            SUM(rounds_played) AS rounds,
            COUNT(*) FILTER (WHERE {_win_expr()}) AS wins,
            COUNT(*) FILTER (WHERE NOT {_win_expr()}) AS losses,
            COUNT(damage) FILTER (WHERE rounds_played IS NOT NULL) AS damage_rounds,
            AVG(adr) AS avg_adr,
            MIN(finished_at) AS first_match_at,
            MAX(finished_at) AS last_match_at,
            {_sums_select()}
        FROM rows
        GROUP BY map_name
        ORDER BY matches DESC, map_name;
    """

    with get_connection() as connection:
        rows = _fetch_dicts(connection, query, params)

    result = []
    for row in rows:
        metrics = compute_metrics(row)
        result.append({
            "map": row["map_name"],
            **{k: metrics[k] for k in (
                "matches", "rounds", "wins", "losses", "win_rate", "kd", "kr",
                "adr", "hs_percent", "entry_win_rate", "utility_damage_per_match",
            )},
        })
    return result


def get_matches(f: StatsFilter):
    cte, params = _filtered_rows_cte(f)
    query = cte + f"""
        SELECT faceit_match_id, map_name, started_at, finished_at, rounds_played,
               CASE WHEN player_team_number = 2 THEN team2_score ELSE team1_score END
                   AS player_score,
               CASE WHEN player_team_number = 2 THEN team1_score ELSE team2_score END
                   AS opponent_score,
               {_win_expr()} AS win,
               kills, deaths, assists, kd, kr, adr, hs_percent, mvps,
               entry_count, entry_wins, first_kills,
               one_v_one_count, one_v_one_wins, one_v_two_count, one_v_two_wins,
               utility_damage, flash_count, enemies_flashed, sniper_kills
        FROM rows
        ORDER BY finished_at DESC NULLS LAST;
    """

    with get_connection() as connection:
        rows = _fetch_dicts(connection, query, params)

    if not rows:
        get_player_profile(f.nickname)

    for row in rows:
        for key, value in row.items():
            row[key] = _num(value)
        row["match_id"] = row.pop("faceit_match_id")
        row["map"] = row.pop("map_name")
        row["result"] = None if row["win"] is None else ("WIN" if row["win"] else "LOSS")

    return rows


def get_player_match(nickname, match_id):
    """Один матч игрока из базы: дата, результат и номер команды. None, если нет."""

    query = f"""
        SELECT m.faceit_match_id AS match_id, m.map_name AS map, m.started_at, m.finished_at,
               m.rounds_played, s.player_team_number,
               COALESCE(s.win, m.winner = s.player_team_number::text) AS win
        FROM player_match_stats s
        JOIN matches m ON m.id = s.match_id
        JOIN players p ON p.id = s.player_id
        WHERE lower(p.nickname) = lower(%s) AND m.faceit_match_id = %s
        LIMIT 1;
    """
    with get_connection() as connection:
        rows = _fetch_dicts(connection, query, (nickname, match_id))
    return rows[0] if rows else None


def compare_metrics(stats_a, stats_b, metrics=COMPARE_METRICS):
    """Таблица «A / B / разница» и кто лучше по каждому показателю."""

    rows = []
    for metric in metrics:
        a = stats_a.get(metric)
        b = stats_b.get(metric)
        diff = round(a - b, 3) if isinstance(a, (int, float)) and isinstance(b, (int, float)) else None

        better = None
        if diff:
            a_better = diff < 0 if metric in LOWER_IS_BETTER else diff > 0
            better = "a" if a_better else "b"
        if metric in ("matches", "rounds"):
            better = None

        rows.append({"metric": metric, "a": a, "b": b, "diff": diff, "better": better})
    return rows


def compare_players(filter_a: StatsFilter, nickname_b: str):
    """Два игрока с одинаковыми фильтрами."""

    filter_b = replace(filter_a, nickname=nickname_b)
    stats_a = get_stats(filter_a)
    stats_b = get_stats(filter_b)

    maps_a = {m["map"]: m for m in get_map_stats(filter_a)}
    maps_b = {m["map"]: m for m in get_map_stats(filter_b)}
    common_maps = [
        {"map": name, "a": maps_a[name], "b": maps_b[name]}
        for name in maps_a if name in maps_b
    ]

    return {
        "a": stats_a,
        "b": stats_b,
        "comparison": compare_metrics(stats_a, stats_b),
        "common_maps": common_maps,
        "form": {
            "a": _form(filter_a),
            "b": _form(filter_b),
        },
    }


def compare_periods(filter_a: StatsFilter, filter_b: StatsFilter):
    """Один игрок, два периода (A — обычно новый, B — старый)."""

    stats_a = get_stats(filter_a)
    stats_b = get_stats(filter_b)
    return {
        "a": stats_a,
        "b": stats_b,
        "comparison": compare_metrics(stats_a, stats_b),
    }


def _form(f: StatsFilter):
    """Форма по матчам для графика: K/D и ADR от старых к новым."""

    return [
        {"finished_at": m["finished_at"], "kd": m["kd"], "adr": m["adr"], "win": m["win"]}
        for m in reversed(get_matches(f))
    ]


# Фиксированные пороги, пока в базе мало игроков одного уровня.
# p25 / avg / p75 примерно для уровней 8–10 FACEIT.
DEFAULT_BENCHMARKS = {
    "kd": {"p25": 0.9, "avg": 1.05, "p75": 1.2},
    "kr": {"p25": 0.68, "avg": 0.76, "p75": 0.84},
    "adr": {"p25": 72.0, "avg": 80.0, "p75": 88.0},
    "hs_percent": {"p25": 42.0, "avg": 49.0, "p75": 56.0},
    "win_rate": {"p25": 45.0, "avg": 50.0, "p75": 55.0},
    "entry_rate": {"p25": 0.12, "avg": 0.17, "p75": 0.22},
    "entry_win_rate": {"p25": 45.0, "avg": 52.0, "p75": 58.0},
    "first_kills_per_round": {"p25": 0.07, "avg": 0.09, "p75": 0.12},
    "clutch_1v1_win_rate": {"p25": 40.0, "avg": 50.0, "p75": 60.0},
    "clutch_1v2_win_rate": {"p25": 10.0, "avg": 20.0, "p75": 30.0},
    "utility_per_match": {"p25": 5.5, "avg": 8.0, "p75": 10.0},
    "utility_damage_per_match": {"p25": 65.0, "avg": 110.0, "p75": 165.0},
    "utility_success_rate": {"p25": 20.0, "avg": 28.0, "p75": 36.0},
    "flashes_per_match": {"p25": 3.5, "avg": 5.5, "p75": 8.0},
    "flash_success_rate": {"p25": 40.0, "avg": 50.0, "p75": 58.0},
    "enemies_flashed_per_match": {"p25": 2.5, "avg": 4.5, "p75": 6.5},
    "sniper_kill_share": {"p25": 2.0, "avg": 10.0, "p75": 25.0},
    "multikills_per_round": {"p25": 0.1, "avg": 0.13, "p75": 0.16},
    # Убийства с пистолетов (пистолетки и эко). В базе среднее около 0.12 за раунд
    "pistol_kills_per_round": {"p25": 0.1, "avg": 0.125, "p75": 0.15},
}

BENCHMARK_MIN_PLAYERS = 10
BENCHMARK_MIN_MATCHES = 20


def get_benchmarks(skill_level=None):
    """Среднее и квартили по игрокам того же уровня из базы.

    Пока игроков этого уровня меньше BENCHMARK_MIN_PLAYERS,
    возвращаются фиксированные пороги DEFAULT_BENCHMARKS.
    """

    if skill_level is not None:
        query = f"""
            SELECT p.nickname,
                   COUNT(*) AS matches,
                   SUM(m.rounds_played) AS rounds,
                   COUNT(*) FILTER (WHERE COALESCE(s.win, m.winner = s.player_team_number::text)) AS wins,
                   COUNT(*) FILTER (WHERE NOT COALESCE(s.win, m.winner = s.player_team_number::text)) AS losses,
                   COUNT(s.damage) FILTER (WHERE m.rounds_played IS NOT NULL) AS damage_rounds,
                   AVG(s.adr) AS avg_adr,
                   {", ".join(f"SUM(s.{c}) AS {c}" for c in SUM_COLUMNS)}
            FROM player_match_stats s
            JOIN players p ON p.id = s.player_id
            JOIN matches m ON m.id = s.match_id
            WHERE p.skill_level = %s
            GROUP BY p.nickname
            HAVING COUNT(*) >= %s;
        """
        with get_connection() as connection:
            players = _fetch_dicts(connection, query, (skill_level, BENCHMARK_MIN_MATCHES))

        if len(players) >= BENCHMARK_MIN_PLAYERS:
            per_player = [compute_metrics(p) for p in players]
            result = {}
            for metric in DEFAULT_BENCHMARKS:
                values = sorted(v[metric] for v in per_player if v.get(metric) is not None)
                if len(values) < BENCHMARK_MIN_PLAYERS:
                    result[metric] = DEFAULT_BENCHMARKS[metric]
                    continue
                result[metric] = {
                    "p25": _percentile(values, 0.25),
                    "avg": round(sum(values) / len(values), 3),
                    "p75": _percentile(values, 0.75),
                }
            return {
                "skill_level": skill_level,
                "source": "database",
                "players": len(players),
                "metrics": result,
            }

    return {
        "skill_level": skill_level,
        "source": "default_thresholds",
        "players": 0,
        "metrics": DEFAULT_BENCHMARKS,
    }


def _percentile(values, q):
    if not values:
        return None
    position = (len(values) - 1) * q
    low = int(position)
    high = min(low + 1, len(values) - 1)
    return round(values[low] + (values[high] - values[low]) * (position - low), 3)


# ---------- строки матчей для целей, дневника и норм ----------

def get_match_rows(nickname, limit=600):
    """Последние матчи игрока со всеми суммируемыми полями (новые первыми).

    Один запрос к базе, дальше цели, недели и «до/после» считаются в Python
    через aggregate_rows.
    """

    cte, params = _filtered_rows_cte(StatsFilter(nickname, last_n=limit))
    query = cte + f"""
        SELECT finished_at, map_name, rounds_played, damage, adr,
               {_win_expr()} AS won,
               {", ".join(SUM_COLUMNS)}
        FROM rows ORDER BY finished_at DESC NULLS LAST;
    """
    with get_connection() as connection:
        rows = _fetch_dicts(connection, query, params)
    if not rows:
        get_player_profile(nickname)
    return rows


def aggregate_rows(rows):
    """Показатели compute_metrics по списку строк матчей (как SQL-агрегат get_stats)."""

    def total(key):
        values = [_num(r.get(key)) for r in rows if r.get(key) is not None]
        return sum(values) if values else None

    adrs = [_num(r["adr"]) for r in rows if r.get("adr") is not None]
    dates = [r["finished_at"] for r in rows if r.get("finished_at")]
    won = [r.get("won", r.get("win")) for r in rows]
    sums = {
        "matches": len(rows),
        "rounds": total("rounds_played"),
        "wins": sum(1 for w in won if w is True),
        "losses": sum(1 for w in won if w is False),
        "damage_rounds": sum(1 for r in rows
                             if r.get("damage") is not None and r.get("rounds_played") is not None),
        "avg_adr": sum(adrs) / len(adrs) if adrs else None,
        "first_match_at": min(dates) if dates else None,
        "last_match_at": max(dates) if dates else None,
        **{c: total(c) for c in SUM_COLUMNS},
    }
    return compute_metrics(sums)
