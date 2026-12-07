"""Схема БД. Все команды идемпотентны: их можно запускать на новой
и на уже существующей базе (локальной или Supabase)."""

from psycopg import sql


# Колонки, которые появились после первой версии схемы.
# Для старых баз они добавляются через ALTER TABLE ... ADD COLUMN IF NOT EXISTS.
EXTRA_COLUMNS = {
    "players": [
        ("skill_level", "INTEGER"),
        ("last_synced_at", "TIMESTAMPTZ"),
    ],
    "matches": [
        ("game_mode", "VARCHAR(20)"),
        ("competition_type", "VARCHAR(50)"),
    ],
    "player_match_stats": [
        ("player_team_number", "INTEGER"),
        ("win", "BOOLEAN"),
        ("kr", "NUMERIC(6, 2)"),
        ("mvps", "INTEGER"),
        ("double_kills", "INTEGER"),
        ("triple_kills", "INTEGER"),
        ("quadro_kills", "INTEGER"),
        ("penta_kills", "INTEGER"),
        ("first_kills", "INTEGER"),
        ("entry_count", "INTEGER"),
        ("entry_wins", "INTEGER"),
        ("one_v_one_count", "INTEGER"),
        ("one_v_one_wins", "INTEGER"),
        ("one_v_two_count", "INTEGER"),
        ("one_v_two_wins", "INTEGER"),
        ("clutch_kills", "INTEGER"),
        ("utility_count", "INTEGER"),
        ("utility_damage", "NUMERIC(10, 2)"),
        ("utility_successes", "INTEGER"),
        ("utility_enemies", "INTEGER"),
        ("flash_count", "INTEGER"),
        ("flash_successes", "INTEGER"),
        ("enemies_flashed", "INTEGER"),
        ("sniper_kills", "INTEGER"),
        ("pistol_kills", "INTEGER"),
        ("knife_kills", "INTEGER"),
        ("zeus_kills", "INTEGER"),
        ("import_version", "INTEGER"),
    ],
}


BASE_TABLES = [
    """
    CREATE TABLE IF NOT EXISTS players (
        id BIGSERIAL PRIMARY KEY,
        faceit_player_id VARCHAR(100) UNIQUE NOT NULL,
        nickname VARCHAR(100) NOT NULL,
        steam_id VARCHAR(32),
        country VARCHAR(10),
        current_elo INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS matches (
        id BIGSERIAL PRIMARY KEY,
        faceit_match_id VARCHAR(150) UNIQUE NOT NULL,
        map_name VARCHAR(100),
        started_at TIMESTAMPTZ,
        finished_at TIMESTAMPTZ,
        rounds_played INTEGER,
        team1_score INTEGER,
        team2_score INTEGER,
        winner VARCHAR(100),
        demo_path TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS player_match_stats (
        id BIGSERIAL PRIMARY KEY,
        player_id BIGINT NOT NULL REFERENCES players(id) ON DELETE CASCADE,
        match_id BIGINT NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
        kills INTEGER DEFAULT 0,
        deaths INTEGER DEFAULT 0,
        assists INTEGER DEFAULT 0,
        kd NUMERIC(6, 2),
        adr NUMERIC(6, 2),
        hs_kills INTEGER DEFAULT 0,
        hs_percent NUMERIC(6, 2),
        kast NUMERIC(6, 2),
        damage INTEGER DEFAULT 0,
        opening_kills INTEGER DEFAULT 0,
        opening_deaths INTEGER DEFAULT 0,
        trade_kills INTEGER DEFAULT 0,
        clutches_played INTEGER DEFAULT 0,
        clutches_won INTEGER DEFAULT 0,
        ct_kills INTEGER DEFAULT 0,
        ct_deaths INTEGER DEFAULT 0,
        t_kills INTEGER DEFAULT 0,
        t_deaths INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (player_id, match_id)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS position_stats (
        id BIGSERIAL PRIMARY KEY,
        player_id BIGINT NOT NULL REFERENCES players(id) ON DELETE CASCADE,
        match_id BIGINT NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
        position_name VARCHAR(100) NOT NULL,
        kills INTEGER DEFAULT 0,
        deaths INTEGER DEFAULT 0,
        kd NUMERIC(6, 2),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (player_id, match_id, position_name)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS elo_history (
        id BIGSERIAL PRIMARY KEY,
        player_id BIGINT NOT NULL REFERENCES players(id) ON DELETE CASCADE,
        elo INTEGER,
        skill_level INTEGER,
        recorded_at TIMESTAMPTZ DEFAULT now()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS ai_advice_cache (
        cache_key VARCHAR(64) PRIMARY KEY,
        response TEXT NOT NULL,
        created_at TIMESTAMPTZ DEFAULT now()
    );
    """,
    # ---------- пользователи сайта ----------
    """
    CREATE TABLE IF NOT EXISTS users (
        id BIGSERIAL PRIMARY KEY,
        username VARCHAR(32) NOT NULL,
        password_hash TEXT NOT NULL,
        faceit_nickname VARCHAR(100),
        created_at TIMESTAMPTZ DEFAULT now(),
        last_login_at TIMESTAMPTZ
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS user_sessions (
        token_hash CHAR(64) PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        created_at TIMESTAMPTZ DEFAULT now(),
        expires_at TIMESTAMPTZ NOT NULL,
        user_agent VARCHAR(200)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS ai_reports (
        id VARCHAR(32) PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        nickname VARCHAR(100) NOT NULL,
        question TEXT,
        data JSONB NOT NULL,
        created_at TIMESTAMPTZ DEFAULT now()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS saved_players (
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        nickname VARCHAR(100) NOT NULL,
        created_at TIMESTAMPTZ DEFAULT now(),
        PRIMARY KEY (user_id, nickname)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS ai_requests (
        id BIGSERIAL PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        status VARCHAR(20) NOT NULL,
        created_at TIMESTAMPTZ DEFAULT now()
    );
    """,
    # ---------- цели и дневник тренировок пользователя ----------
    """
    CREATE TABLE IF NOT EXISTS user_goals (
        id BIGSERIAL PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        nickname VARCHAR(100) NOT NULL,
        metric VARCHAR(40) NOT NULL,
        target NUMERIC(10, 3) NOT NULL,
        start_value NUMERIC(10, 3),
        direction VARCHAR(4) NOT NULL DEFAULT 'up',
        deadline DATE,
        achieved_at TIMESTAMPTZ,
        archived BOOLEAN NOT NULL DEFAULT false,
        created_at TIMESTAMPTZ DEFAULT now()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS training_log (
        id BIGSERIAL PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        day DATE NOT NULL,
        activity VARCHAR(20) NOT NULL,
        minutes INTEGER NOT NULL,
        note VARCHAR(300),
        created_at TIMESTAMPTZ DEFAULT now()
    );
    """,
    # ---------- нормы уровня: игроки из матчей пользователей (FACEIT Data API) ----------
    """
    CREATE TABLE IF NOT EXISTS level_sampled_matches (
        faceit_match_id VARCHAR(150) PRIMARY KEY,
        players INTEGER NOT NULL DEFAULT 0,
        sampled_at TIMESTAMPTZ DEFAULT now()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS level_samples (
        faceit_match_id VARCHAR(150) NOT NULL,
        faceit_player_id VARCHAR(100) NOT NULL,
        skill_level INTEGER NOT NULL,
        finished_at TIMESTAMPTZ,
        rounds_played INTEGER,
        win BOOLEAN,
        adr NUMERIC(6, 2),
        damage INTEGER,
        """ + ",\n        ".join(
            f"{c} {'NUMERIC(10, 2)' if c == 'utility_damage' else 'INTEGER'}"
            for c in (
                "kills", "deaths", "assists", "hs_kills", "mvps",
                "double_kills", "triple_kills", "quadro_kills", "penta_kills",
                "first_kills", "entry_count", "entry_wins",
                "one_v_one_count", "one_v_one_wins", "one_v_two_count", "one_v_two_wins",
                "clutch_kills", "utility_count", "utility_damage", "utility_successes",
                "utility_enemies", "flash_count", "flash_successes", "enemies_flashed",
                "sniper_kills", "pistol_kills", "knife_kills", "zeus_kills",
            )
        ) + """,
        created_at TIMESTAMPTZ DEFAULT now(),
        PRIMARY KEY (faceit_match_id, faceit_player_id)
    );
    """,
]


INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_matches_map ON matches(map_name);",
    "CREATE INDEX IF NOT EXISTS idx_matches_finished ON matches(finished_at);",
    "CREATE INDEX IF NOT EXISTS idx_player_stats_player ON player_match_stats(player_id);",
    "CREATE INDEX IF NOT EXISTS idx_player_stats_match ON player_match_stats(match_id);",
    "CREATE INDEX IF NOT EXISTS idx_positions_player ON position_stats(player_id);",
    "CREATE INDEX IF NOT EXISTS idx_positions_match ON position_stats(match_id);",
    "CREATE INDEX IF NOT EXISTS idx_elo_history_player ON elo_history(player_id, recorded_at);",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(lower(username));",
    "CREATE INDEX IF NOT EXISTS idx_sessions_user ON user_sessions(user_id);",
    "CREATE INDEX IF NOT EXISTS idx_ai_reports_user ON ai_reports(user_id, created_at DESC);",
    "CREATE INDEX IF NOT EXISTS idx_ai_requests_user ON ai_requests(user_id, created_at);",
    "CREATE INDEX IF NOT EXISTS idx_goals_user ON user_goals(user_id, created_at);",
    "CREATE INDEX IF NOT EXISTS idx_training_user ON training_log(user_id, day);",
    "CREATE INDEX IF NOT EXISTS idx_level_samples_level ON level_samples(skill_level, finished_at);",
]


# Таблицы с данными пользователей. В Supabase таблицы схемы public видны через
# REST API по публичному anon-ключу; RLS без политик закрывает этот доступ,
# а сервер подключается владельцем таблиц и RLS не затрагивает.
PRIVATE_TABLES = ["users", "user_sessions", "ai_reports", "saved_players", "ai_requests",
                  "user_goals", "training_log", "level_samples", "level_sampled_matches"]


def apply_schema(connection):
    """Создаёт таблицы и добавляет недостающие колонки."""

    for statement in BASE_TABLES:
        connection.execute(statement)

    for table, columns in EXTRA_COLUMNS.items():
        for column_name, column_type in columns:
            connection.execute(
                sql.SQL("ALTER TABLE {} ADD COLUMN IF NOT EXISTS {} " + column_type).format(
                    sql.Identifier(table),
                    sql.Identifier(column_name),
                )
            )

    for statement in INDEXES:
        connection.execute(statement)

    for table in PRIVATE_TABLES:
        connection.execute(
            sql.SQL("ALTER TABLE {} ENABLE ROW LEVEL SECURITY").format(sql.Identifier(table))
        )
