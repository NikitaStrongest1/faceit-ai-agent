"""Пользователи сайта: сессии, личные ИИ-разборы, сохранённые игроки, учёт ИИ-запросов.

Все запросы, которые читают или меняют данные пользователя, фильтруются по user_id:
чужие разборы недоступны даже по прямой ссылке.
"""

from datetime import datetime, timedelta, timezone

from psycopg.types.json import Jsonb

from services.database import get_connection

USER_FIELDS = "id, username, faceit_nickname, created_at, last_login_at"


class UsernameTakenError(Exception):
    pass


def _user(row):
    if not row:
        return None
    return dict(zip(("id", "username", "faceit_nickname", "created_at", "last_login_at"), row))


# ---------- пользователи ----------

def create_user(username, password_hash):
    with get_connection() as connection:
        exists = connection.execute(
            "SELECT 1 FROM users WHERE lower(username) = lower(%s);", (username,)
        ).fetchone()
        if exists:
            raise UsernameTakenError(username)
        row = connection.execute(
            f"INSERT INTO users (username, password_hash) VALUES (%s, %s) RETURNING {USER_FIELDS};",
            (username, password_hash),
        ).fetchone()
    return _user(row)


def get_user_with_hash(username):
    with get_connection() as connection:
        row = connection.execute(
            f"SELECT {USER_FIELDS}, password_hash FROM users WHERE lower(username) = lower(%s);",
            (username,),
        ).fetchone()
    if not row:
        return None
    user = _user(row[:5])
    user["password_hash"] = row[5]
    return user


def get_password_hash(user_id):
    with get_connection() as connection:
        row = connection.execute("SELECT password_hash FROM users WHERE id = %s;", (user_id,)).fetchone()
    return row[0] if row else None


def touch_login(user_id):
    with get_connection() as connection:
        connection.execute("UPDATE users SET last_login_at = now() WHERE id = %s;", (user_id,))


def update_password(user_id, password_hash):
    with get_connection() as connection:
        connection.execute("UPDATE users SET password_hash = %s WHERE id = %s;", (password_hash, user_id))


def update_profile(user_id, faceit_nickname):
    with get_connection() as connection:
        row = connection.execute(
            f"UPDATE users SET faceit_nickname = %s WHERE id = %s RETURNING {USER_FIELDS};",
            (faceit_nickname, user_id),
        ).fetchone()
    return _user(row)


def delete_user(user_id):
    """Удаляет пользователя; сессии, разборы и сохранённые игроки удаляются каскадом."""

    with get_connection() as connection:
        connection.execute("DELETE FROM users WHERE id = %s;", (user_id,))


# ---------- сессии ----------

def create_session(user_id, token_hash, ttl_days, user_agent=None):
    expires = datetime.now(timezone.utc) + timedelta(days=ttl_days)
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM user_sessions WHERE user_id = %s AND expires_at < now();", (user_id,)
        )
        connection.execute(
            "INSERT INTO user_sessions (token_hash, user_id, expires_at, user_agent) VALUES (%s, %s, %s, %s);",
            (token_hash, user_id, expires, (user_agent or "")[:200]),
        )


def get_session_user(token_hash):
    with get_connection() as connection:
        row = connection.execute(
            f"""
            SELECT {", ".join("u." + f.strip() for f in USER_FIELDS.split(","))}
            FROM user_sessions s JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = %s AND s.expires_at > now();
            """,
            (token_hash,),
        ).fetchone()
    return _user(row)


def delete_session(token_hash):
    with get_connection() as connection:
        connection.execute("DELETE FROM user_sessions WHERE token_hash = %s;", (token_hash,))


def delete_user_sessions(user_id, keep_token_hash=None):
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM user_sessions WHERE user_id = %s AND token_hash IS DISTINCT FROM %s;",
            (user_id, keep_token_hash),
        )


def count_sessions(user_id):
    with get_connection() as connection:
        return connection.execute(
            "SELECT count(*) FROM user_sessions WHERE user_id = %s AND expires_at > now();", (user_id,)
        ).fetchone()[0]


# ---------- ИИ-разборы ----------

def list_reports(user_id, limit=50):
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, nickname, question, created_at,
                   data->'filter', (data ? 'error'), data->'report'->>'score'
            FROM ai_reports WHERE user_id = %s
            ORDER BY created_at DESC LIMIT %s;
            """,
            (user_id, limit),
        ).fetchall()
    return [
        {"id": r[0], "nickname": r[1], "question": r[2] or "", "created": r[3],
         "filter": r[4] or {}, "error": bool(r[5]), "score": r[6]}
        for r in rows
    ]


def get_report(user_id, report_id):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT data, created_at FROM ai_reports WHERE id = %s AND user_id = %s;",
            (report_id, user_id),
        ).fetchone()
    if not row:
        return None
    return {**row[0], "id": report_id, "created": row[1]}


def save_report(user_id, report_id, nickname, question, data, created_at=None, keep=None):
    """Сохраняет разбор; keep — сколько последних разборов оставить (старые удаляются)."""

    data = {k: v for k, v in data.items() if k not in ("id", "created")}
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO ai_reports (id, user_id, nickname, question, data, created_at)
            VALUES (%s, %s, %s, %s, %s, COALESCE(%s, now()));
            """,
            (report_id, user_id, nickname, question, Jsonb(data), created_at),
        )
        if keep:
            _trim(connection, user_id, keep)


def set_report_done(user_id, report_id, done):
    with get_connection() as connection:
        row = connection.execute(
            """
            UPDATE ai_reports SET data = jsonb_set(data, '{done}', %s)
            WHERE id = %s AND user_id = %s RETURNING id;
            """,
            (Jsonb(done), report_id, user_id),
        ).fetchone()
    return bool(row)


def delete_report(user_id, report_id):
    with get_connection() as connection:
        row = connection.execute(
            "DELETE FROM ai_reports WHERE id = %s AND user_id = %s RETURNING id;", (report_id, user_id)
        ).fetchone()
    return bool(row)


def _trim(connection, user_id, keep):
    connection.execute(
        """
        DELETE FROM ai_reports WHERE user_id = %s AND id NOT IN (
            SELECT id FROM ai_reports WHERE user_id = %s ORDER BY created_at DESC LIMIT %s);
        """,
        (user_id, user_id, keep),
    )


def trim_reports(user_id, keep):
    """Оставляет только последние keep разборов пользователя."""

    with get_connection() as connection:
        _trim(connection, user_id, keep)


# ---------- сохранённые игроки ----------

def list_saved_players(user_id):
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT s.nickname, s.created_at, p.current_elo, p.skill_level, p.country
            FROM saved_players s
            LEFT JOIN players p ON lower(p.nickname) = lower(s.nickname)
            WHERE s.user_id = %s ORDER BY s.created_at DESC;
            """,
            (user_id,),
        ).fetchall()
    return [dict(zip(("nickname", "saved_at", "current_elo", "skill_level", "country"), r)) for r in rows]


def count_saved_players(user_id):
    with get_connection() as connection:
        return connection.execute(
            "SELECT count(*) FROM saved_players WHERE user_id = %s;", (user_id,)
        ).fetchone()[0]


def save_player(user_id, nickname):
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO saved_players (user_id, nickname) VALUES (%s, %s) ON CONFLICT DO NOTHING;",
            (user_id, nickname),
        )


def remove_saved_player(user_id, nickname):
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM saved_players WHERE user_id = %s AND lower(nickname) = lower(%s);",
            (user_id, nickname),
        )


# ---------- учёт запросов к ИИ ----------

def log_ai_request(user_id, status):
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO ai_requests (user_id, status) VALUES (%s, %s);", (user_id, status)
        )


def count_ai_requests(user_id, hours=24, statuses=("ai",)):
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT count(*) FROM ai_requests
            WHERE user_id = %s AND status = ANY(%s) AND created_at > now() - make_interval(hours => %s);
            """,
            (user_id, list(statuses), hours),
        ).fetchone()[0]
