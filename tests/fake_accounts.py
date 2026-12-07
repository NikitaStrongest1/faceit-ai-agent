"""Хранилище пользователей в памяти: те же функции, что в services.accounts, без базы."""

import copy
import itertools
from datetime import datetime, timedelta, timezone

from services.accounts import UsernameTakenError


class FakeAccounts:
    UsernameTakenError = UsernameTakenError

    def __init__(self):
        self.users = {}
        self.sessions = {}
        self.reports = {}
        self.saved = {}
        self.ai_log = []
        self._ids = itertools.count(1)
        self._tick = itertools.count()

    def _now(self):
        # строго растущее время, чтобы порядок разборов был однозначным
        return datetime.now(timezone.utc) + timedelta(microseconds=next(self._tick))

    def _public(self, user):
        return {k: v for k, v in user.items() if k != "password_hash"} if user else None

    # пользователи
    def create_user(self, username, password_hash):
        if any(u["username"].lower() == username.lower() for u in self.users.values()):
            raise UsernameTakenError(username)
        uid = next(self._ids)
        self.users[uid] = {"id": uid, "username": username, "faceit_nickname": None,
                           "created_at": self._now(), "last_login_at": None,
                           "password_hash": password_hash}
        return self._public(self.users[uid])

    def get_user_with_hash(self, username):
        for u in self.users.values():
            if u["username"].lower() == username.lower():
                return dict(u)
        return None

    def get_password_hash(self, user_id):
        return self.users.get(user_id, {}).get("password_hash")

    def touch_login(self, user_id):
        self.users[user_id]["last_login_at"] = self._now()

    def update_password(self, user_id, password_hash):
        self.users[user_id]["password_hash"] = password_hash

    def update_profile(self, user_id, faceit_nickname):
        self.users[user_id]["faceit_nickname"] = faceit_nickname
        return self._public(self.users[user_id])

    def delete_user(self, user_id):
        self.users.pop(user_id, None)
        self.sessions = {k: v for k, v in self.sessions.items() if v["user_id"] != user_id}
        self.reports = {k: v for k, v in self.reports.items() if v["user_id"] != user_id}
        self.saved.pop(user_id, None)

    # сессии
    def create_session(self, user_id, token_hash, ttl_days, user_agent=None):
        self.sessions[token_hash] = {"user_id": user_id,
                                     "expires_at": self._now() + timedelta(days=ttl_days)}

    def get_session_user(self, token_hash):
        s = self.sessions.get(token_hash)
        if not s or s["expires_at"] < self._now() or s["user_id"] not in self.users:
            return None
        return self._public(self.users[s["user_id"]])

    def delete_session(self, token_hash):
        self.sessions.pop(token_hash, None)

    def delete_user_sessions(self, user_id, keep_token_hash=None):
        self.sessions = {k: v for k, v in self.sessions.items()
                         if v["user_id"] != user_id or k == keep_token_hash}

    def count_sessions(self, user_id):
        return sum(1 for s in self.sessions.values() if s["user_id"] == user_id)

    # разборы
    def list_reports(self, user_id, limit=50):
        rows = sorted((r for r in self.reports.values() if r["user_id"] == user_id),
                      key=lambda r: r["created"], reverse=True)[:limit]
        return [{"id": r["id"], "nickname": r["nickname"], "question": r["question"],
                 "created": r["created"], "filter": r["data"].get("filter") or {},
                 "error": "error" in r["data"],
                 "score": (r["data"].get("report") or {}).get("score")} for r in rows]

    def get_report(self, user_id, report_id):
        r = self.reports.get(report_id)
        if not r or r["user_id"] != user_id:
            return None
        return {**copy.deepcopy(r["data"]), "id": report_id, "created": r["created"]}

    def save_report(self, user_id, report_id, nickname, question, data, created_at=None, keep=None):
        self.reports[report_id] = {"id": report_id, "user_id": user_id, "nickname": nickname,
                                   "question": question, "data": copy.deepcopy(data),
                                   "created": created_at or self._now()}
        if keep:
            self.trim_reports(user_id, keep)

    def set_report_done(self, user_id, report_id, done):
        r = self.reports.get(report_id)
        if not r or r["user_id"] != user_id:
            return False
        r["data"]["done"] = done
        return True

    def delete_report(self, user_id, report_id):
        r = self.reports.get(report_id)
        if not r or r["user_id"] != user_id:
            return False
        del self.reports[report_id]
        return True

    def trim_reports(self, user_id, keep):
        for r in self.list_reports(user_id, 10 ** 6)[keep:]:
            del self.reports[r["id"]]

    # сохранённые игроки
    def list_saved_players(self, user_id):
        return [{"nickname": n, "saved_at": None, "current_elo": None, "skill_level": None,
                 "country": None} for n in reversed(self.saved.get(user_id, []))]

    def count_saved_players(self, user_id):
        return len(self.saved.get(user_id, []))

    def save_player(self, user_id, nickname):
        items = self.saved.setdefault(user_id, [])
        if nickname.lower() not in [n.lower() for n in items]:
            items.append(nickname)

    def remove_saved_player(self, user_id, nickname):
        self.saved[user_id] = [n for n in self.saved.get(user_id, []) if n.lower() != nickname.lower()]

    # учёт ИИ
    def log_ai_request(self, user_id, status):
        self.ai_log.append((user_id, status))

    def count_ai_requests(self, user_id, hours=24, statuses=("ai",)):
        return sum(1 for uid, st in self.ai_log if uid == user_id and st in statuses)
