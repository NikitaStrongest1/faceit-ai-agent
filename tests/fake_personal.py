"""Цели и дневник тренировок в памяти: те же функции, что в services.personal, без базы."""

import itertools
from datetime import datetime, timezone


class FakePersonal:
    def __init__(self):
        self.goals = {}
        self.entries = {}
        self._ids = itertools.count(1)

    # цели
    def list_goals(self, user_id, include_archived=False):
        items = [dict(g) for g in self.goals.values()
                 if g["user_id"] == user_id and (include_archived or not g["archived"])]
        items.sort(key=lambda g: (g["archived"], -g["id"]))
        return [{k: v for k, v in g.items() if k != "user_id"} for g in items]

    def count_goals(self, user_id):
        return sum(1 for g in self.goals.values() if g["user_id"] == user_id and not g["archived"])

    def create_goal(self, user_id, nickname, metric, target, start_value, direction, deadline=None):
        gid = next(self._ids)
        self.goals[gid] = {"id": gid, "user_id": user_id, "nickname": nickname, "metric": metric,
                           "target": target, "start_value": start_value, "direction": direction,
                           "deadline": deadline, "achieved_at": None, "archived": False,
                           "created_at": datetime.now(timezone.utc)}
        return self.get_goal(user_id, gid)

    def get_goal(self, user_id, goal_id):
        g = self.goals.get(goal_id)
        if not g or g["user_id"] != user_id:
            return None
        return {k: v for k, v in g.items() if k != "user_id"}

    def update_goal(self, user_id, goal_id, **changes):
        g = self.goals.get(goal_id)
        if not g or g["user_id"] != user_id:
            return None
        g.update({k: v for k, v in changes.items()
                  if k in ("target", "direction", "deadline", "archived", "achieved_at")})
        return self.get_goal(user_id, goal_id)

    def delete_goal(self, user_id, goal_id):
        if self.get_goal(user_id, goal_id) is None:
            return False
        del self.goals[goal_id]
        return True

    # дневник
    def list_entries(self, user_id, limit=200):
        items = [e for e in self.entries.values() if e["user_id"] == user_id]
        items.sort(key=lambda e: (e["day"], e["id"]), reverse=True)
        return [{k: v for k, v in e.items() if k != "user_id"} for e in items[:limit]]

    def count_entries_on(self, user_id, day):
        return sum(1 for e in self.entries.values() if e["user_id"] == user_id and e["day"] == day)

    def add_entry(self, user_id, day, activity, minutes, note=None):
        eid = next(self._ids)
        self.entries[eid] = {"id": eid, "user_id": user_id, "day": day, "activity": activity,
                             "minutes": minutes, "note": note, "created_at": datetime.now(timezone.utc)}
        return {k: v for k, v in self.entries[eid].items() if k != "user_id"}

    def delete_entry(self, user_id, entry_id):
        e = self.entries.get(entry_id)
        if not e or e["user_id"] != user_id:
            return False
        del self.entries[entry_id]
        return True
