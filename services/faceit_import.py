"""Импорт матчей FACEIT в PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from services.database import get_connection, save_player
from services.faceit_api import (
    get_match_stats,
    get_player,
    iter_player_history,
)


# Версия формата строки player_match_stats. Матчи с меньшей версией
# импортируются заново, чтобы заполнить новые поля.
IMPORT_VERSION = 3

# sync_player не ходит в FACEIT чаще, чем раз в столько минут
DEFAULT_SYNC_INTERVAL_MINUTES = 10


FETCH_WORKERS = 4


class PlayerNotFoundError(Exception):
    pass


def to_int(value):
    try:
        if value is None:
            return None
        return int(float(str(value).replace(",", ".")))
    except (ValueError, TypeError):
        return None


def to_float(value):
    try:
        if value is None:
            return None
        value = str(value).replace(",", ".").replace("%", "").strip()
        return float(value)
    except (ValueError, TypeError):
        return None


def normalize_stat_name(name):
    return "".join(char.lower() for char in str(name) if char.isalnum())


def get_stat(stats, *names):
    if not isinstance(stats, dict):
        return None

    normalized_stats = {}
    for key, value in stats.items():
        # setdefault: при совпадении («Headshots» и «Headshots %») не перезаписываем
        normalized_stats.setdefault(normalize_stat_name(key), value)

    for name in names:
        # Сначала точное имя, потом нормализованное
        value = stats.get(name)
        if value is None or str(value).strip() in ("", "-"):
            value = normalized_stats.get(normalize_stat_name(name))
        if value is not None and str(value).strip() not in ("", "-"):
            return value

    return None


def convert_timestamp(value):
    if value is None:
        return None

    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, tz=timezone.utc)

        if isinstance(value, str):
            try:
                return datetime.fromtimestamp(float(value), tz=timezone.utc)
            except ValueError:
                return datetime.fromisoformat(value.replace("Z", "+00:00"))

    except (ValueError, TypeError, OverflowError):
        return None

    return None


# Колонка в player_match_stats -> (функция преобразования, названия полей FACEIT)
PLAYER_STAT_FIELDS = {
    "kills": (to_int, ("Kills",)),
    "deaths": (to_int, ("Deaths",)),
    "assists": (to_int, ("Assists",)),
    "kd": (to_float, ("K/D Ratio",)),
    "kr": (to_float, ("K/R Ratio",)),
    "adr": (to_float, ("ADR",)),
    "damage": (to_int, ("Damage",)),
    "hs_kills": (to_int, ("Headshots",)),
    "hs_percent": (to_float, ("Headshots %",)),
    "mvps": (to_int, ("MVPs",)),
    "double_kills": (to_int, ("Double Kills",)),
    "triple_kills": (to_int, ("Triple Kills",)),
    "quadro_kills": (to_int, ("Quadro Kills",)),
    "penta_kills": (to_int, ("Penta Kills",)),
    "first_kills": (to_int, ("First Kills",)),
    "entry_count": (to_int, ("Entry Count", "Total Entry Count")),
    "entry_wins": (to_int, ("Entry Wins", "Total Entry Wins")),
    "one_v_one_count": (to_int, ("1v1Count", "1v1 Count")),
    "one_v_one_wins": (to_int, ("1v1Wins", "1v1 Wins")),
    "one_v_two_count": (to_int, ("1v2Count", "1v2 Count")),
    "one_v_two_wins": (to_int, ("1v2Wins", "1v2 Wins")),
    "clutch_kills": (to_int, ("Clutch Kills",)),
    "utility_count": (to_int, ("Utility Count",)),
    "utility_damage": (to_float, ("Utility Damage",)),
    "utility_successes": (to_int, ("Utility Successes",)),
    "utility_enemies": (to_int, ("Utility Enemies",)),
    "flash_count": (to_int, ("Flash Count",)),
    "flash_successes": (to_int, ("Flash Successes",)),
    "enemies_flashed": (to_int, ("Enemies Flashed",)),
    "sniper_kills": (to_int, ("Sniper Kills",)),
    "pistol_kills": (to_int, ("Pistol Kills",)),
    "knife_kills": (to_int, ("Knife Kills",)),
    "zeus_kills": (to_int, ("Zeus Kills",)),
}


def parse_match(match_stats, player_id, history_item=None):
    """Разбирает ответ /matches/{id}/stats для одного игрока.

    Возвращает {"match": {...}, "stats": {...}} или None,
    если игрока в матче нет.
    """

    rounds = (match_stats or {}).get("rounds") or []
    if not rounds:
        return None

    round_data = rounds[0]
    round_stats = round_data.get("round_stats", {})
    teams = round_data.get("teams", [])
    history_item = history_item or {}

    player_stats = None
    player_team_number = None
    team_scores = []
    winner = None

    for team_index, team in enumerate(teams, start=1):
        team_stats = team.get("team_stats", {})
        team_scores.append(to_int(team_stats.get("Final Score")))

        if str(team_stats.get("Team Win")) == "1" or (
            round_stats.get("Winner") and round_stats.get("Winner") == team.get("team_id")
        ):
            winner = str(team_index)

        for current_player in team.get("players", []):
            if current_player.get("player_id") == player_id:
                player_stats = current_player.get("player_stats", {})
                player_team_number = team_index

    if player_stats is None:
        return None

    stats = {
        column: convert(get_stat(player_stats, *names))
        for column, (convert, names) in PLAYER_STAT_FIELDS.items()
    }

    result = get_stat(player_stats, "Result")
    if result is not None:
        win = str(result).strip() == "1"
    elif winner is not None:
        win = winner == str(player_team_number)
    else:
        win = None

    stats["win"] = win
    stats["player_team_number"] = player_team_number

    match = {
        "faceit_match_id": match_stats.get("match_id") or history_item.get("match_id")
        or round_data.get("match_id"),
        "map_name": round_stats.get("Map"),
        "rounds_played": to_int(round_stats.get("Rounds")),
        "team1_score": team_scores[0] if len(team_scores) > 0 else None,
        "team2_score": team_scores[1] if len(team_scores) > 1 else None,
        "winner": winner,
        "started_at": convert_timestamp(history_item.get("started_at")),
        "finished_at": convert_timestamp(history_item.get("finished_at")),
        "game_mode": history_item.get("game_mode") or round_data.get("game_mode"),
        "competition_type": history_item.get("competition_type"),
    }

    return {"match": match, "stats": stats}


def save_match(connection, player_db_id, parsed):
    match = parsed["match"]
    stats = parsed["stats"]

    match_columns = list(match.keys())
    update_match = ", ".join(
        f"{col} = COALESCE(EXCLUDED.{col}, matches.{col})"
        for col in match_columns if col != "faceit_match_id"
    )

    match_db_id = connection.execute(
        f"""
        INSERT INTO matches ({", ".join(match_columns)})
        VALUES ({", ".join(["%s"] * len(match_columns))})
        ON CONFLICT (faceit_match_id) DO UPDATE SET {update_match}
        RETURNING id;
        """,
        [match[col] for col in match_columns],
    ).fetchone()[0]

    stats = dict(stats, import_version=IMPORT_VERSION)
    stat_columns = list(stats.keys())
    update_stats = ", ".join(f"{col} = EXCLUDED.{col}" for col in stat_columns)

    connection.execute(
        f"""
        INSERT INTO player_match_stats (player_id, match_id, {", ".join(stat_columns)})
        VALUES (%s, %s, {", ".join(["%s"] * len(stat_columns))})
        ON CONFLICT (player_id, match_id) DO UPDATE SET {update_stats};
        """,
        [player_db_id, match_db_id] + [stats[col] for col in stat_columns],
    )

    return match_db_id


def _imported_match_ids(connection, player_db_id):
    rows = connection.execute(
        """
        SELECT m.faceit_match_id
        FROM player_match_stats s
        JOIN matches m ON m.id = s.match_id
        WHERE s.player_id = %s AND s.import_version >= %s;
        """,
        (player_db_id, IMPORT_VERSION),
    ).fetchall()
    return {row[0] for row in rows}


def get_player_row(nickname):
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT id, faceit_player_id, last_synced_at
            FROM players WHERE lower(nickname) = lower(%s)
            ORDER BY updated_at DESC LIMIT 1;
            """,
            (nickname,),
        ).fetchone()


def sync_player(nickname, max_matches=None, force=False,
                min_interval_minutes=DEFAULT_SYNC_INTERVAL_MINUTES, verbose=False):
    """Загружает новые матчи игрока в базу.

    max_matches=None — вся история. Уже импортированные матчи пропускаются.
    Без force синхронизация не чаще раза в min_interval_minutes.
    """

    log = print if verbose else (lambda *args, **kwargs: None)

    existing = get_player_row(nickname)
    if existing and not force and existing[2] is not None:
        if datetime.now(timezone.utc) - existing[2] < timedelta(minutes=min_interval_minutes):
            return {
                "player_db_id": existing[0],
                "skipped_recent_sync": True,
                "imported": 0,
                "already_imported": None,
                "failed": 0,
            }

    player = get_player(nickname, raise_errors=True)
    if not player or not player.get("player_id"):
        raise PlayerNotFoundError(nickname)

    player_id = player["player_id"]
    player_db_id = save_player(player)
    log("Игрок:", player.get("nickname"), "| ID в базе:", player_db_id)

    history = list(iter_player_history(player_id, max_matches=max_matches))
    log("Матчей в истории FACEIT:", len(history))

    imported = 0
    failed = 0

    with get_connection() as connection:
        done = _imported_match_ids(connection, player_db_id)
        todo = [
            item for item in history
            if item.get("match_id") and item["match_id"] not in done
            and item.get("status", "finished").lower() == "finished"
        ]
        log("Новых матчей для загрузки:", len(todo))

        # Статистику матчей качаем заранее в несколько потоков, а сохраняем
        # по порядку: так импорт нового игрока идёт примерно вдвое быстрее.
        prefetch = ThreadPoolExecutor(max_workers=FETCH_WORKERS)
        try:
            stats_iter = prefetch.map(lambda it: get_match_stats(it["match_id"]), todo)

            for item, match_stats in zip(todo, stats_iter):
                parsed = parse_match(match_stats, player_id, item)

                if not parsed:
                    failed += 1
                    continue

                save_match(connection, player_db_id, parsed)
                connection.commit()
                imported += 1

                if verbose:
                    m, s = parsed["match"], parsed["stats"]
                    log(
                        f"  {m['map_name']} {m['team1_score']}:{m['team2_score']} "
                        f"{'WIN' if s['win'] else 'LOSS'} K/D {s['kd']} ADR {s['adr']}"
                    )
        finally:
            prefetch.shutdown(wait=False, cancel_futures=True)

        connection.execute(
            "UPDATE players SET last_synced_at = now() WHERE id = %s;",
            (player_db_id,),
        )

    return {
        "player_db_id": player_db_id,
        "skipped_recent_sync": False,
        "history_matches": len(history),
        "imported": imported,
        "already_imported": len(history) - len(todo),
        "failed": failed,
    }


def import_matches(nickname, limit=20):
    """Совместимость со старым main.py: загружает последние limit матчей."""

    print("\nСинхронизируем матчи FACEIT...")

    try:
        result = sync_player(nickname, max_matches=limit, force=True, verbose=True)
    except PlayerNotFoundError:
        print("Игрок не найден!")
        return None

    print("\n====================================")
    print("FACEIT IMPORT COMPLETED!")
    print("Импортировано матчей:", result["imported"])
    print("Уже были в базе:", result["already_imported"])
    print("Пропущено матчей:", result["failed"])
    print("====================================")

    return result["player_db_id"]
