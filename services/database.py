import logging
import os
from pathlib import Path
import psycopg
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=True)


def _conninfo():
    return psycopg.conninfo.make_conninfo(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        sslmode=os.getenv("DB_SSLMODE") or "prefer",
    )


_pool = None
_pool_warned = False


def _get_pool():
    """Пул соединений: к удалённой базе (Supabase) каждое новое соединение
    стоит около секунды, поэтому сайт переиспользует открытые."""

    global _pool
    if _pool is None:
        from psycopg_pool import ConnectionPool

        _pool = ConnectionPool(
            _conninfo(),
            min_size=1,
            max_size=int(os.getenv("DB_POOL_SIZE", "8")),
            max_idle=300,
            check=ConnectionPool.check_connection,
            open=True,
        )
    return _pool


def get_connection():
    """Соединение для `with get_connection() as connection:`.

    В конце блока изменения сохраняются (при ошибке откатываются).
    Если установлен psycopg-pool, соединение берётся из пула.
    """

    if os.getenv("DB_POOL", "1") != "0":
        try:
            return _get_pool().connection()
        except ImportError:
            global _pool_warned
            if not _pool_warned:
                _pool_warned = True
                logging.getLogger("faceit").warning(
                    "psycopg-pool не установлен: каждое обращение к базе открывает новое "
                    "соединение. Выполните: pip install -r requirements.txt")
    return psycopg.connect(_conninfo())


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
