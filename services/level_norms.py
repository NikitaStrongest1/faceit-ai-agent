"""Нормы для своего уровня FACEIT: показатели игроков того же уровня.

Источник только FACEIT Data API и своя база. Из недавних матчей пользователя
берутся все остальные игроки: /matches/{id} даёт уровень каждого на момент матча,
/matches/{id}/stats — его показатели. Строки копятся в level_samples и общие
для всех пользователей (это публичная статистика FACEIT), поэтому каждый
матч скачивается один раз. Плюс строки игроков того же уровня, уже загруженных
на сайт (player_match_stats).
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from services.database import get_connection
from services.faceit_api import get_match_details
from services.match_details import get_scoreboard
from services.stats_service import SUM_COLUMNS, _fetch_dicts, _percentile, aggregate_rows

# Сколько матчей пользователя разбирать за одно обновление (2 запроса к FACEIT на матч)
MATCHES_PER_REFRESH = 15
RECENT_MATCHES = 40          # кандидаты: последние матчи пользователя
FETCH_WORKERS = 3
SAMPLE_DAYS = 180            # нормы считаются по матчам за последние полгода
MIN_SAMPLES = 30             # меньше строк — «мало данных» по уровню
MIN_METRIC_SAMPLES = 15      # и столько матчей с этим показателем
PLAYER_MATCHES = 50          # «ты»: последние 50 матчей
TOLERANCE = 0.05             # ±5% от нормы — «на уровне»
PP_TOLERANCE = 2.0           # для процентов — ±2 п.п.

NORM_METRICS = (
    "kd", "kr", "adr", "hs_percent", "entry_win_rate", "first_kills_per_round",
    "clutch_1v1_win_rate", "clutch_1v2_win_rate", "multikills_per_round",
    "utility_per_match", "utility_damage_per_match", "flash_success_rate",
    "enemies_flashed_per_match", "pistol_kills_per_round",
)
PERCENT = {"hs_percent", "entry_win_rate", "clutch_1v1_win_rate", "clutch_1v2_win_rate",
           "flash_success_rate"}
STAT_COLUMNS = [c for c in SUM_COLUMNS if c != "damage"]


# ---------- разбор ответов FACEIT ----------

def roster_levels(details):
    """player_id -> уровень на момент матча из /matches/{id}."""

    levels = {}
    for team in ((details or {}).get("teams") or {}).values():
        for p in team.get("roster") or []:
            if p.get("player_id") and p.get("game_skill_level"):
                levels[p["player_id"]] = int(p["game_skill_level"])
    return levels


def sample_rows(match_id, details, board, exclude_player_id=None, finished_at=None):
    """Строки level_samples для всех игроков матча, кроме самого пользователя."""

    levels = roster_levels(details)
    if not board or not levels:
        return []
    if finished_at is None and (details or {}).get("finished_at"):
        finished_at = datetime.fromtimestamp(int(details["finished_at"]), tz=timezone.utc)
    rows = []
    for team in board.get("teams") or []:
        for p in team.get("players") or []:
            pid = p.get("player_id")
            if not pid or pid == exclude_player_id or pid not in levels:
                continue
            rows.append({
                "faceit_match_id": match_id, "faceit_player_id": pid, "skill_level": levels[pid],
                "finished_at": finished_at, "rounds_played": board.get("rounds"),
                "win": bool(team.get("win")), "adr": p.get("adr"), "damage": p.get("damage"),
                **{c: p.get(c) for c in STAT_COLUMNS},
            })
    return rows


# ---------- нормы ----------

def _verdict(metric, value, norm):
    if value is None or norm is None:
        return None
    if metric in PERCENT:
        tol = PP_TOLERANCE
    else:
        tol = abs(norm) * TOLERANCE
    if abs(value - norm) <= tol:
        return "normal"
    return "above" if value > norm else "below"


def norms_from_rows(rows, player_metrics, skill_level):
    """Норма уровня = показатель по всем матчам игроков уровня вместе (как у одного игрока
    со всеми этими матчами); разброс p25–p75 — по отдельным матчам."""

    pooled = aggregate_rows(rows) if rows else {}
    per_match = [aggregate_rows([r]) for r in rows]
    players = len({r.get("faceit_player_id") for r in rows})
    items = []
    for m in NORM_METRICS:
        values = sorted(v[m] for v in per_match if v.get(m) is not None)
        enough = len(values) >= MIN_METRIC_SAMPLES and len(rows) >= MIN_SAMPLES
        norm = pooled.get(m) if enough else None
        value = player_metrics.get(m)
        items.append({
            "metric": m, "value": value, "norm": norm,
            "p25": _percentile(values, 0.25) if enough else None,
            "p75": _percentile(values, 0.75) if enough else None,
            "samples": len(values),
            "diff": round(value - norm, 3) if value is not None and norm is not None else None,
            "verdict": _verdict(m, value, norm),
        })
    return {
        "skill_level": skill_level,
        "samples": len(rows),
        "players": players,
        "enough": len(rows) >= MIN_SAMPLES,
        "metrics": items,
    }


# ---------- база ----------

def load_level_rows(skill_level, exclude_player_id=None, days=SAMPLE_DAYS):
    """Матчи игроков уровня: level_samples + уже загруженные игроки этого уровня."""

    since = datetime.now(timezone.utc) - timedelta(days=days)
    cols = ", ".join(STAT_COLUMNS)
    scols = ", ".join(f"s.{c}" for c in STAT_COLUMNS)
    query = f"""
        SELECT faceit_match_id, faceit_player_id, finished_at, rounds_played, win AS won,
               adr, damage, {cols}
        FROM level_samples
        WHERE skill_level = %s AND finished_at >= %s AND faceit_player_id IS DISTINCT FROM %s
        UNION ALL
        SELECT m.faceit_match_id, p.faceit_player_id, m.finished_at, m.rounds_played,
               COALESCE(s.win, m.winner = s.player_team_number::text) AS won,
               s.adr, s.damage, {scols}
        FROM player_match_stats s
        JOIN players p ON p.id = s.player_id
        JOIN matches m ON m.id = s.match_id
        WHERE p.skill_level = %s AND m.finished_at >= %s
          AND p.faceit_player_id IS DISTINCT FROM %s
          AND NOT EXISTS (SELECT 1 FROM level_samples l WHERE l.faceit_match_id = m.faceit_match_id
                          AND l.faceit_player_id = p.faceit_player_id);
    """
    with get_connection() as connection:
        return _fetch_dicts(connection, query, (skill_level, since, exclude_player_id,
                                                skill_level, since, exclude_player_id))


def pending_matches(nickname, limit=RECENT_MATCHES):
    """Недавние матчи игрока, которые ещё не разобраны для норм (новые первыми)."""

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT m.faceit_match_id, m.finished_at
            FROM player_match_stats s
            JOIN matches m ON m.id = s.match_id
            JOIN players p ON p.id = s.player_id
            WHERE lower(p.nickname) = lower(%s)
              AND m.faceit_match_id NOT LIKE 'CSGO-%%'
              AND m.finished_at >= now() - make_interval(days => %s)
              AND NOT EXISTS (SELECT 1 FROM level_sampled_matches x
                              WHERE x.faceit_match_id = m.faceit_match_id)
            ORDER BY m.finished_at DESC NULLS LAST
            LIMIT %s;
            """,
            (nickname, SAMPLE_DAYS, limit),
        ).fetchall()
    return [(r[0], r[1]) for r in rows]


SAMPLE_COLUMNS = ["faceit_match_id", "faceit_player_id", "skill_level", "finished_at",
                  "rounds_played", "win", "adr", "damage", *STAT_COLUMNS]


def save_samples(batch):
    """batch: [(match_id, rows)]. Всё одним соединением: к удалённой базе каждое стоит дорого."""

    if not batch:
        return
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.executemany(
                f"""
                INSERT INTO level_samples ({", ".join(SAMPLE_COLUMNS)})
                VALUES ({", ".join(["%s"] * len(SAMPLE_COLUMNS))})
                ON CONFLICT (faceit_match_id, faceit_player_id) DO NOTHING;
                """,
                [[row.get(c) for c in SAMPLE_COLUMNS] for _, rows in batch for row in rows],
            )
            cursor.executemany(
                """
                INSERT INTO level_sampled_matches (faceit_match_id, players) VALUES (%s, %s)
                ON CONFLICT (faceit_match_id) DO UPDATE SET players = EXCLUDED.players, sampled_at = now();
                """,
                [(match_id, len(rows)) for match_id, rows in batch],
            )


def _fetch(match_id):
    details = get_match_details(match_id, raise_errors=True)
    board = get_scoreboard(match_id)
    return details, board


def refresh_samples(nickname, own_player_id, max_matches=MATCHES_PER_REFRESH):
    """Скачивает игроков из ещё не разобранных матчей пользователя. Возвращает счётчики."""

    candidates = pending_matches(nickname)
    todo = candidates[:max_matches]
    batch = []
    failed = 0
    with ThreadPoolExecutor(max_workers=FETCH_WORKERS) as pool:
        futures = [(mid, fin, pool.submit(_fetch, mid)) for mid, fin in todo]
        for match_id, finished_at, future in futures:
            try:
                details, board = future.result()
            except Exception:  # матч недоступен или FACEIT ответил ошибкой: попробуем позже
                failed += 1
                continue
            batch.append((match_id, sample_rows(match_id, details, board, own_player_id, finished_at)))
    save_samples(batch)
    return {"matches": len(batch), "failed": failed,
            "samples_added": sum(len(rows) for _, rows in batch),
            "pending_left": max(0, len(candidates) - len(batch) - failed)}


def build_norms(profile, player_rows):
    """Нормы уровня игрока и его показатели за последние PLAYER_MATCHES матчей."""

    level = profile.get("skill_level")
    if not level:
        return {"skill_level": None, "samples": 0, "players": 0, "enough": False, "metrics": []}
    rows = load_level_rows(level, profile.get("faceit_player_id"))
    mine = aggregate_rows(player_rows[:PLAYER_MATCHES]) if player_rows else {}
    result = norms_from_rows(rows, mine, level)
    result["player_matches"] = min(len(player_rows), PLAYER_MATCHES)
    return result
