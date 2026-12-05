
from services.database import get_connection


# Общая статистика
def get_overall_stats(player_db_id):

    with get_connection() as connection:

        result = connection.execute(
            """
            SELECT
                COUNT(*) AS matches_played,
                COALESCE(SUM(s.kills), 0) AS total_kills,
                COALESCE(SUM(s.deaths), 0) AS total_deaths,
                COALESCE(SUM(s.assists), 0) AS total_assists,

                ROUND(
                    SUM(s.kills)::numeric /
                    NULLIF(SUM(s.deaths), 0), 2
                ) AS overall_kd,

                ROUND(AVG(s.adr), 2) AS average_adr,

                ROUND(
                    SUM(s.hs_kills)::numeric * 100 /
                    NULLIF(SUM(s.kills), 0), 2
                ) AS hs_percent,

                COALESCE(SUM(s.damage), 0) AS total_damage,

                ROUND(AVG(s.kills), 2) AS average_kills,
                ROUND(AVG(s.deaths), 2) AS average_deaths,
                ROUND(AVG(s.assists), 2) AS average_assists

            FROM player_match_stats s
            WHERE s.player_id = %s;
            """,
            (player_db_id,)
        )

        row = result.fetchone()

        columns = [
            "matches_played",
            "total_kills",
            "total_deaths",
            "total_assists",
            "overall_kd",
            "average_adr",
            "hs_percent",
            "total_damage",
            "average_kills",
            "average_deaths",
            "average_assists"
        ]

        return dict(zip(columns, row))


# Статистика по картам
def get_map_stats(player_db_id):

    with get_connection() as connection:

        result = connection.execute(
            """
            SELECT
                m.map_name,
                COUNT(*) AS matches_played,
                ROUND(AVG(s.kills), 2) AS avg_kills,
                ROUND(AVG(s.deaths), 2) AS avg_deaths,
                ROUND(AVG(s.kd), 2) AS avg_kd,
                ROUND(AVG(s.adr), 2) AS avg_adr,
                ROUND(AVG(s.hs_percent), 2) AS avg_hs_percent

            FROM player_match_stats s
            JOIN matches m ON m.id = s.match_id

            WHERE s.player_id = %s

            GROUP BY m.map_name
            ORDER BY matches_played DESC;
            """,
            (player_db_id,)
        )

        return result.fetchall()


# Победы, поражения и Win Rate
def get_win_stats(player_db_id):

    with get_connection() as connection:

        result = connection.execute(
            """
            SELECT
                COUNT(*) FILTER (
                    WHERE m.winner IN ('1', '2')
                ) AS completed_matches,

                COUNT(*) FILTER (
                    WHERE m.winner = s.player_team_number::text
                ) AS wins,

                COUNT(*) FILTER (
                    WHERE m.winner IN ('1', '2')
                    AND m.winner != s.player_team_number::text
                ) AS losses,

                ROUND(
                    COUNT(*) FILTER (
                        WHERE m.winner = s.player_team_number::text
                    )::numeric * 100 /
                    NULLIF(
                        COUNT(*) FILTER (
                            WHERE m.winner IN ('1', '2')
                        ), 0
                    ),
                    2
                ) AS win_rate

            FROM player_match_stats s
            JOIN matches m ON m.id = s.match_id

            WHERE s.player_id = %s;
            """,
            (player_db_id,)
        )

        row = result.fetchone()

        columns = [
            "completed_matches",
            "wins",
            "losses",
            "win_rate"
        ]

        return dict(zip(columns, row))


# Последние матчи
def get_recent_matches(player_db_id, limit=10):

    with get_connection() as connection:

        result = connection.execute(
            """
            SELECT
                m.map_name,
                m.finished_at,

                CASE
                    WHEN s.player_team_number = 1
                    THEN m.team1_score
                    WHEN s.player_team_number = 2
                    THEN m.team2_score
                END AS player_score,

                CASE
                    WHEN s.player_team_number = 1
                    THEN m.team2_score
                    WHEN s.player_team_number = 2
                    THEN m.team1_score
                END AS opponent_score,

                CASE
                    WHEN m.winner IS NULL THEN 'UNKNOWN'
                    WHEN m.winner = s.player_team_number::text
                    THEN 'WIN'
                    ELSE 'LOSS'
                END AS match_result,

                s.kills,
                s.deaths,
                s.assists,
                s.kd,
                s.adr,
                s.hs_percent

            FROM player_match_stats s
            JOIN matches m ON m.id = s.match_id

            WHERE s.player_id = %s

            ORDER BY m.finished_at DESC
            LIMIT %s;
            """,
            (player_db_id, limit)
        )

        return result.fetchall()


def get_duel_stats(player_db_id):

    with get_connection() as connection:

        result = connection.execute(
            """
            SELECT
                COUNT(entry_count),
                SUM(entry_count),
                SUM(entry_wins),

                COUNT(one_v_one_count),
                SUM(one_v_one_count),
                SUM(one_v_one_wins)

            FROM player_match_stats
            WHERE player_id = %s;
            """,
            (player_db_id,)
        ).fetchone()

    (
        entry_matches,
        entry_attempts,
        entry_wins,
        clutch_matches,
        clutch_attempts,
        clutch_wins
    ) = result

    if entry_matches:
        entry_attempts = int(entry_attempts or 0)
        entry_wins = int(entry_wins or 0)

        entry_losses = entry_attempts - entry_wins

        entry_win_rate = round(
            entry_wins / entry_attempts * 100, 2
        ) if entry_attempts > 0 else None

    else:
        entry_attempts = None
        entry_wins = None
        entry_losses = None
        entry_win_rate = None

    if clutch_matches:
        clutch_attempts = int(clutch_attempts or 0)
        clutch_wins = int(clutch_wins or 0)

        clutch_losses = clutch_attempts - clutch_wins

        clutch_win_rate = round(
            clutch_wins / clutch_attempts * 100, 2
        ) if clutch_attempts > 0 else None

    else:
        clutch_attempts = None
        clutch_wins = None
        clutch_losses = None
        clutch_win_rate = None

    return {
        "entry_matches": entry_matches,
        "entry_attempts": entry_attempts,
        "entry_wins": entry_wins,
        "entry_losses": entry_losses,
        "entry_win_rate": entry_win_rate,

        "clutch_attempts": clutch_attempts,
        "clutch_wins": clutch_wins,
        "clutch_losses": clutch_losses,
        "clutch_win_rate": clutch_win_rate
    }

def get_grenade_stats(player_db_id):

    with get_connection() as connection:

        result = connection.execute(
            """
            SELECT
                COUNT(utility_count),
                SUM(utility_count),
                SUM(utility_damage),
                SUM(utility_successes),

                COUNT(flash_count),
                SUM(flash_count),
                SUM(flash_successes),
                SUM(enemies_flashed)

            FROM player_match_stats
            WHERE player_id = %s;
            """,
            (player_db_id,)
        ).fetchone()

    (
        utility_matches,
        utility_count,
        utility_damage,
        utility_successes,

        flash_matches,
        flash_count,
        flash_successes,
        enemies_flashed
    ) = result

    if utility_matches:
        utility_count = int(utility_count or 0)
        utility_damage = float(utility_damage or 0)
        utility_successes = int(utility_successes or 0)

        utility_success_rate = round(
            utility_successes / utility_count * 100, 2
        ) if utility_count > 0 else None

        avg_utility_damage = round(
            utility_damage / utility_matches, 2
        )

    else:
        utility_count = None
        utility_damage = None
        utility_successes = None
        utility_success_rate = None
        avg_utility_damage = None

    if flash_matches:
        flash_count = int(flash_count or 0)
        flash_successes = int(flash_successes or 0)
        enemies_flashed = int(enemies_flashed or 0)

        flash_success_rate = round(
            flash_successes / flash_count * 100, 2
        ) if flash_count > 0 else None

    else:
        flash_count = None
        flash_successes = None
        enemies_flashed = None
        flash_success_rate = None

    return {
        "utility_count": utility_count,
        "utility_damage": utility_damage,
        "utility_successes": utility_successes,
        "utility_success_rate": utility_success_rate,
        "avg_utility_damage": avg_utility_damage,

        "flash_count": flash_count,
        "flash_successes": flash_successes,
        "flash_success_rate": flash_success_rate,
        "enemies_flashed": enemies_flashed
    }
