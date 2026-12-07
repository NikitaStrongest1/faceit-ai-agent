
import os
from pathlib import Path

import psycopg
from psycopg import sql
from dotenv import load_dotenv

from services.schema import apply_schema


# Загружаем настройки
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "faceit_analytics")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_SSLMODE = os.getenv("DB_SSLMODE", "prefer")


def create_database():

    if not DB_PASSWORD:
        raise ValueError("Не указан DB_PASSWORD в файле .env")

    # Подключаемся к служебной базе PostgreSQL
    print("Подключаемся к PostgreSQL...")

    with psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname="postgres",
        user=DB_USER,
        password=DB_PASSWORD,
        sslmode=DB_SSLMODE,
        autocommit=True
    ) as connection:

        # Проверяем существование базы
        result = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s",
            (DB_NAME,)
        ).fetchone()

        if result:
            print(f"База {DB_NAME} уже существует.")
        else:
            connection.execute(
                sql.SQL("CREATE DATABASE {}").format(
                    sql.Identifier(DB_NAME)
                )
            )
            print(f"База {DB_NAME} успешно создана.")

    # Подключаемся к нашей базе и применяем схему
    print("\nСоздаём и обновляем таблицы...")

    with psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        sslmode=DB_SSLMODE
    ) as connection:
        apply_schema(connection)

    print("\n" + "=" * 45)
    print("DATABASE IS READY!")
    print("=" * 45)
    print("Database:", DB_NAME)
    print("Tables: players, matches, player_match_stats, position_stats,")
    print("        elo_history, ai_advice_cache, users, user_sessions,")
    print("        ai_reports, saved_players, ai_requests")


if __name__ == "__main__":
    create_database()
