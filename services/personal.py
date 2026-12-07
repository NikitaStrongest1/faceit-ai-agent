"""Личные данные пользователя: цели и дневник тренировок.

Каждый запрос фильтруется по user_id: чужие цели и записи недоступны даже по id.
"""

from services.database import get_connection

GOAL_FIELDS = ("id", "nickname", "metric", "target", "start_value", "direction", "deadline",
               "achieved_at", "archived", "created_at")
ENTRY_FIELDS = ("id", "day", "activity", "minutes", "note", "created_at")


def _rows(cursor, fields):
    return [dict(zip(fields, r)) for r in cursor.fetchall()]


# ---------- цели ----------

def list_goals(user_id, include_archived=False):
    with get_connection() as connection:
        cursor = connection.execute(
            f"""
            SELECT {", ".join(GOAL_FIELDS)} FROM user_goals
            WHERE user_id = %s AND (%s OR NOT archived)
            ORDER BY archived, created_at DESC;
            """,
            (user_id, include_archived),
        )
        return _rows(cursor, GOAL_FIELDS)


def count_goals(user_id):
    with get_connection() as connection:
        return connection.execute(
            "SELECT count(*) FROM user_goals WHERE user_id = %s AND NOT archived;", (user_id,)
        ).fetchone()[0]


def create_goal(user_id, nickname, metric, target, start_value, direction, deadline=None):
    with get_connection() as connection:
        cursor = connection.execute(
            f"""
            INSERT INTO user_goals (user_id, nickname, metric, target, start_value, direction, deadline)
            VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING {", ".join(GOAL_FIELDS)};
            """,
            (user_id, nickname, metric, target, start_value, direction, deadline),
        )
        return _rows(cursor, GOAL_FIELDS)[0]


def update_goal(user_id, goal_id, **changes):
    """changes: target, direction, deadline, archived, achieved_at. None, если цели нет."""

    allowed = {k: v for k, v in changes.items()
               if k in ("target", "direction", "deadline", "archived", "achieved_at")}
    if not allowed:
        return get_goal(user_id, goal_id)
    sets = ", ".join(f"{k} = %s" for k in allowed)
    with get_connection() as connection:
        cursor = connection.execute(
            f"UPDATE user_goals SET {sets} WHERE id = %s AND user_id = %s "
            f"RETURNING {', '.join(GOAL_FIELDS)};",
            (*allowed.values(), goal_id, user_id),
        )
        rows = _rows(cursor, GOAL_FIELDS)
    return rows[0] if rows else None


def get_goal(user_id, goal_id):
    with get_connection() as connection:
        cursor = connection.execute(
            f"SELECT {', '.join(GOAL_FIELDS)} FROM user_goals WHERE id = %s AND user_id = %s;",
            (goal_id, user_id),
        )
        rows = _rows(cursor, GOAL_FIELDS)
    return rows[0] if rows else None


def delete_goal(user_id, goal_id):
    with get_connection() as connection:
        row = connection.execute(
            "DELETE FROM user_goals WHERE id = %s AND user_id = %s RETURNING id;", (goal_id, user_id)
        ).fetchone()
    return bool(row)


# ---------- дневник тренировок ----------

def list_entries(user_id, limit=200):
    with get_connection() as connection:
        cursor = connection.execute(
            f"""
            SELECT {", ".join(ENTRY_FIELDS)} FROM training_log
            WHERE user_id = %s ORDER BY day DESC, id DESC LIMIT %s;
            """,
            (user_id, limit),
        )
        return _rows(cursor, ENTRY_FIELDS)


def count_entries_on(user_id, day):
    with get_connection() as connection:
        return connection.execute(
            "SELECT count(*) FROM training_log WHERE user_id = %s AND day = %s;", (user_id, day)
        ).fetchone()[0]


def add_entry(user_id, day, activity, minutes, note=None):
    with get_connection() as connection:
        cursor = connection.execute(
            f"""
            INSERT INTO training_log (user_id, day, activity, minutes, note)
            VALUES (%s, %s, %s, %s, %s) RETURNING {", ".join(ENTRY_FIELDS)};
            """,
            (user_id, day, activity, minutes, note),
        )
        return _rows(cursor, ENTRY_FIELDS)[0]


def delete_entry(user_id, entry_id):
    with get_connection() as connection:
        row = connection.execute(
            "DELETE FROM training_log WHERE id = %s AND user_id = %s RETURNING id;", (entry_id, user_id)
        ).fetchone()
    return bool(row)
