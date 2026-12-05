import os
from pathlib import Path
import psycopg
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=True)


def get_connection():
    return psycopg.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        sslmode=os.getenv("DB_SSLMODE", "prefer")
    )


if __name__ == "__main__":
    with get_connection() as connection:
        result = connection.execute(
            "SELECT current_database();"
        ).fetchone()

        print("Подключение успешно!")
        print("Database:", result[0])


def save_player(player):
    """Сохраняет профиль игрока и точку истории ELO. Возвращает id в базе."""

    cs2 = player.get("games", {}).get("cs2", {})

    with get_connection() as connection:
        player_db_id = connection.execute(
            """
            INSERT INTO players (
                faceit_player_id, nickname, steam_id, country,
                current_elo, skill_level
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (faceit_player_id)
            DO UPDATE SET
                nickname = EXCLUDED.nickname,
                steam_id = EXCLUDED.steam_id,
                country = EXCLUDED.country,
                current_elo = EXCLUDED.current_elo,
                skill_level = EXCLUDED.skill_level,
                updated_at = CURRENT_TIMESTAMP
            RETURNING id;
            """,
            (
                player["player_id"],
                player["nickname"],
                cs2.get("game_player_id"),
                player.get("country"),
                cs2.get("faceit_elo"),
                cs2.get("skill_level"),
            ),
        ).fetchone()[0]

        # Новая точка ELO, только если значение изменилось
        connection.execute(
            """
            INSERT INTO elo_history (player_id, elo, skill_level)
            SELECT %s, %s, %s
            WHERE %s IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM elo_history h
                WHERE h.player_id = %s
                  AND h.id = (SELECT max(id) FROM elo_history WHERE player_id = %s)
                  AND h.elo = %s
            );
            """,
            (
                player_db_id, cs2.get("faceit_elo"), cs2.get("skill_level"),
                cs2.get("faceit_elo"), player_db_id, player_db_id, cs2.get("faceit_elo"),
            ),
        )

    return player_db_id
