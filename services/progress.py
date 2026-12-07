"""Цели по показателям и дневник тренировок: расчёты без базы.

Все функции получают строки матчей (stats_service.get_match_rows, новые первыми)
и записи пользователя, а возвращают обычные dict для JSON.
"""

from datetime import date, datetime, timedelta, timezone

from services.stats_service import LOWER_IS_BETTER, aggregate_rows

# Показатели, на которые можно поставить цель: ключ -> сколько последних матчей
# считать «текущим значением». Клатчи редкие, поэтому окно больше.
GOAL_METRICS = {
    "kd": 20, "kr": 20, "adr": 20, "hs_percent": 20, "win_rate": 20,
    "entry_win_rate": 30, "first_kills_per_round": 20,
    "clutch_1v1_win_rate": 50, "clutch_1v2_win_rate": 50,
    "utility_damage_per_match": 20, "flash_success_rate": 20,
    "enemies_flashed_per_match": 20, "multikills_per_round": 20,
    "pistol_kills_per_round": 30,
}
# Пределы цели, чтобы не сохранить опечатку вроде K/D 100
GOAL_LIMITS = {
    "kd": (0.1, 5), "kr": (0.1, 3), "adr": (20, 250), "hs_percent": (1, 100),
    "win_rate": (1, 100), "entry_win_rate": (1, 100), "first_kills_per_round": (0.01, 1),
    "clutch_1v1_win_rate": (1, 100), "clutch_1v2_win_rate": (1, 100),
    "utility_damage_per_match": (1, 1000), "flash_success_rate": (1, 100),
    "enemies_flashed_per_match": (0.1, 50), "multikills_per_round": (0.01, 1),
    "pistol_kills_per_round": (0.01, 1),
}
MAX_GOALS = 10
GOAL_WEEKS = 12

# Виды тренировок в дневнике -> показатели матчей, на которые они должны влиять
ACTIVITIES = {
    "dm": {"ru": "Deathmatch", "en": "Deathmatch",
           "metrics": ("kd", "hs_percent", "adr", "kr")},
    "duels": {"ru": "Дуэли 1v1", "en": "1v1 duels",
              "metrics": ("kd", "hs_percent", "entry_win_rate")},
    "aim": {"ru": "Аим-карты", "en": "Aim maps",
            "metrics": ("hs_percent", "kd", "kr")},
    "prefire": {"ru": "Префайры", "en": "Prefires",
                "metrics": ("entry_win_rate", "first_kills_per_round", "kd")},
    "clutch": {"ru": "Клатчи", "en": "Clutches",
               "metrics": ("clutch_1v1_win_rate", "clutch_1v2_win_rate")},
    "retake": {"ru": "Ретейки", "en": "Retakes",
               "metrics": ("clutch_1v1_win_rate", "kd", "adr")},
    "nades": {"ru": "Раскидки", "en": "Lineups",
              "metrics": ("utility_damage_per_match", "flash_success_rate", "enemies_flashed_per_match")},
    "pistols": {"ru": "Пистолеты", "en": "Pistols",
                "metrics": ("pistol_kills_per_round", "kd")},
    "other": {"ru": "Другое", "en": "Other",
              "metrics": ("kd", "adr", "win_rate")},
}
JOURNAL_DAYS = 90            # анализируем тренировки за последние 90 дней
BEFORE_MATCHES = 20          # «до»: столько матчей перед первой тренировкой
MIN_AFTER_MATCHES = 5        # «после»: меньше — рано делать выводы
# Изменение меньше порога считаем шумом: доля для обычных показателей,
# процентные пункты для процентов
REL_THRESHOLD = 0.05
PP_THRESHOLD = 3.0
PERCENT_METRICS = {"hs_percent", "win_rate", "entry_win_rate", "clutch_1v1_win_rate",
                   "clutch_1v2_win_rate", "flash_success_rate"}


def _as_date(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _float(v):
    return None if v is None else float(v)


def is_better(metric, a, b):
    """a лучше b?"""

    return a < b if metric in LOWER_IS_BETTER else a > b


def change_kind(metric, before, after):
    """better / worse / same с учётом шума."""

    if before is None or after is None:
        return None
    diff = after - before
    if metric in PERCENT_METRICS:
        significant = abs(diff) >= PP_THRESHOLD
    else:
        significant = abs(diff) >= abs(before) * REL_THRESHOLD if before else diff != 0
    if not significant:
        return "same"
    return "better" if is_better(metric, after, before) else "worse"


# ---------- цели ----------

def current_value(metric, rows):
    """Текущее значение: показатель за последние GOAL_METRICS[metric] матчей."""

    window = rows[:GOAL_METRICS.get(metric, 20)]
    return aggregate_rows(window).get(metric) if window else None


def week_start(day):
    return day - timedelta(days=day.weekday())


def weekly(rows, weeks=GOAL_WEEKS, today=None):
    """Показатели по неделям (понедельник — начало), старые первыми; пустые недели тоже."""

    today = today or datetime.now(timezone.utc).date()
    first = week_start(today) - timedelta(weeks=weeks - 1)
    buckets = {first + timedelta(weeks=i): [] for i in range(weeks)}
    for row in rows:
        day = _as_date(row.get("finished_at"))
        if day and day >= first:
            buckets.setdefault(week_start(day), []).append(row)
    result = []
    for start in sorted(buckets):
        items = buckets[start]
        result.append({"week": start.isoformat(), "matches": len(items),
                       "metrics": aggregate_rows(items) if items else None})
    return result


def goal_progress(goal, rows, weeks_data=None):
    """Прогресс цели: текущее значение, процент пути от старта до цели, недели."""

    metric = goal["metric"]
    target = _float(goal["target"])
    start = _float(goal.get("start_value"))
    direction = goal.get("direction") or "up"
    current = current_value(metric, rows)

    reached = None
    progress = None
    if current is not None:
        reached = current >= target if direction == "up" else current <= target
        if start is not None and start != target:
            progress = (current - start) / (target - start) * 100
            progress = round(max(0.0, min(100.0, progress)), 1)
        elif reached is not None:
            progress = 100.0 if reached else 0.0

    weeks_data = weeks_data if weeks_data is not None else weekly(rows)
    created = _as_date(goal.get("created_at"))
    return {
        **goal,
        "target": target,
        "start_value": start,
        "current": current,
        "window": GOAL_METRICS.get(metric, 20),
        "progress": progress,
        "reached": reached,
        "weeks": [
            {"week": w["week"], "matches": w["matches"],
             "value": (w["metrics"] or {}).get(metric),
             "after_start": bool(created and date.fromisoformat(w["week"]) + timedelta(days=6) >= created)}
            for w in weeks_data
        ],
    }


def validate_goal(metric, target):
    """Проверка цели. Возвращает текст ошибки или None."""

    if metric not in GOAL_METRICS:
        return "Неизвестный показатель для цели"
    lo, hi = GOAL_LIMITS[metric]
    if target is None or not (lo <= target <= hi):
        return f"Цель для этого показателя: от {lo} до {hi}"
    return None


# ---------- дневник тренировок ----------

def _rows_between(rows, start_day=None, end_day=None):
    out = []
    for r in rows:
        day = _as_date(r.get("finished_at"))
        if day is None:
            continue
        if start_day and day < start_day:
            continue
        if end_day and day > end_day:
            continue
        out.append(r)
    return out


def compare_block(metrics, before_rows, after_rows):
    before = aggregate_rows(before_rows) if before_rows else {}
    after = aggregate_rows(after_rows) if after_rows else {}
    items = []
    for m in metrics:
        b, a = before.get(m), after.get(m)
        items.append({"metric": m, "before": b, "after": a,
                      "diff": round(a - b, 3) if a is not None and b is not None else None,
                      "change": change_kind(m, b, a)})
    return items


def verdict(items, after_matches):
    """helped / hurt / no_change / too_early по большинству показателей."""

    if after_matches < MIN_AFTER_MATCHES:
        return "too_early"
    better = sum(1 for i in items if i["change"] == "better")
    worse = sum(1 for i in items if i["change"] == "worse")
    if better > worse:
        return "helped"
    if worse > better:
        return "hurt"
    return "no_change"


def journal_effect(entries, rows, today=None):
    """Помогли ли тренировки: матчи до первой тренировки вида против матчей после.

    entries: записи дневника (day, activity, minutes). rows: матчи, новые первыми.
    «До» — последние BEFORE_MATCHES матчей до дня первой тренировки,
    «после» — все матчи начиная с этого дня. Сравнение только по показателям,
    на которые влияет этот вид тренировки.
    """

    today = today or datetime.now(timezone.utc).date()
    since = today - timedelta(days=JOURNAL_DAYS)
    recent = [e for e in entries if _as_date(e["day"]) >= since]
    groups = {}
    for e in recent:
        groups.setdefault(e["activity"], []).append(e)

    def block(key, items, metrics):
        start = min(_as_date(e["day"]) for e in items)
        before_rows = _rows_between(rows, end_day=start - timedelta(days=1))[:BEFORE_MATCHES]
        after_rows = _rows_between(rows, start_day=start)
        compared = compare_block(metrics, before_rows, after_rows)
        return {
            "activity": key,
            "since": start.isoformat(),
            "sessions": len(items),
            "minutes": sum(int(e["minutes"]) for e in items),
            "before_matches": len(before_rows),
            "after_matches": len(after_rows),
            "metrics": compared,
            "verdict": verdict(compared, len(after_rows)) if before_rows else "no_before",
        }

    result = [block(k, v, ACTIVITIES.get(k, ACTIVITIES["other"])["metrics"])
              for k, v in groups.items()]
    result.sort(key=lambda x: x["minutes"], reverse=True)
    overall = block("all", recent, ("kd", "adr", "hs_percent", "win_rate")) if recent else None
    return {"days": JOURNAL_DAYS, "overall": overall, "activities": result}


def weekly_minutes(entries, weeks=GOAL_WEEKS, today=None):
    today = today or datetime.now(timezone.utc).date()
    first = week_start(today) - timedelta(weeks=weeks - 1)
    totals = {(first + timedelta(weeks=i)).isoformat(): 0 for i in range(weeks)}
    for e in entries:
        day = _as_date(e["day"])
        if day >= first:
            key = week_start(day).isoformat()
            totals[key] = totals.get(key, 0) + int(e["minutes"])
    return [{"week": k, "minutes": v} for k, v in sorted(totals.items())]


# ---------- для ИИ-тренера ----------

VERDICT_RU = {"helped": "помогло", "hurt": "показатели упали", "no_change": "без заметных изменений",
              "too_early": "мало матчей после начала", "no_before": "нет матчей до начала"}


def describe_for_ai(goals=None, effect=None, entries=None, norms=None):
    """Короткий текст про цели, дневник и нормы уровня для промпта ИИ."""

    lines = []
    for g in goals or []:
        lines.append(
            f"- Цель: {g['metric']} {'не ниже' if g.get('direction', 'up') == 'up' else 'не выше'} "
            f"{g['target']} (сейчас {g.get('current')}, старт {g.get('start_value')}, "
            f"прогресс {g.get('progress')}%)")
    if entries:
        last = sorted(entries, key=lambda e: str(e["day"]), reverse=True)[:8]
        lines.append("- Последние тренировки: " + "; ".join(
            f"{_as_date(e['day']).isoformat()} {ACTIVITIES.get(e['activity'], {}).get('ru', e['activity'])} "
            f"{e['minutes']} мин" for e in last))
    for a in (effect or {}).get("activities", []):
        changes = ", ".join(
            f"{m['metric']} {m['before']}→{m['after']}" for m in a["metrics"] if m["before"] is not None)
        name = ACTIVITIES.get(a["activity"], {}).get("ru", a["activity"])
        lines.append(f"- {name}: {a['minutes']} мин с {a['since']}, {VERDICT_RU.get(a['verdict'], a['verdict'])}"
                     + (f" ({changes})" if changes else ""))
    if norms and norms.get("metrics"):
        below = [m for m in norms["metrics"] if m.get("verdict") == "below"]
        above = [m for m in norms["metrics"] if m.get("verdict") == "above"]
        fmt = lambda items: ", ".join(f"{m['metric']} {m['value']} (норма {m['norm']})" for m in items)
        if below:
            lines.append(f"- Ниже игроков своего уровня {norms.get('skill_level')}: {fmt(below)}")
        if above:
            lines.append(f"- Выше игроков своего уровня: {fmt(above)}")
    return "\n".join(lines)
