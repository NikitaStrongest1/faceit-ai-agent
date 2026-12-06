"""Что тренировать на Cybershoke: слабое место -> режим или карты мастерской.

Слабое место ищется по оценкам rate_metrics: показатель ниже p25 нормы
уровня игрока считается слабым. Карточки берутся из config/cybershoke_catalog.json.
"""

import json
from functools import lru_cache
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parent.parent / "config" / "cybershoke_catalog.json"

MIN_CLUTCH_ATTEMPTS = 5
MAX_FOCUSES = 3

# Категория -> показатели, по которым она считается слабой
CATEGORY_METRICS = {
    "duels": ("kd", "hs_percent", "kr"),
    "pistols": ("pistol_kills_per_round",),
    "utility": ("utility_per_match", "utility_damage_per_match",
                "utility_success_rate", "flash_success_rate"),
    "clutch": ("clutch_1v1_win_rate", "clutch_1v2_win_rate"),
    "entry": ("entry_win_rate", "first_kills_per_round"),
}

CLUTCH_ATTEMPTS_KEY = {
    "clutch_1v1_win_rate": "clutch_1v1",
    "clutch_1v2_win_rate": "clutch_1v2",
}


@lru_cache(maxsize=4)
def _read_catalog(mtime_ns):
    return json.loads(CATALOG_PATH.read_text("utf-8"))


def load_catalog():
    """Каталог перечитывается, когда файл изменился: перезапуск сервера не нужен."""

    return _read_catalog(CATALOG_PATH.stat().st_mtime_ns)


def _usable(metric, stats, ratings):
    """Показатель есть и данных по нему достаточно."""

    if metric not in ratings:
        return False
    key = CLUTCH_ATTEMPTS_KEY.get(metric)
    if key:
        return ((stats.get(key) or {}).get("count") or 0) >= MIN_CLUTCH_ATTEMPTS
    return True


def _reason(metric, rating):
    return {
        "metric": metric,
        "value": rating["value"],
        "p25": rating["benchmark"]["p25"],
        "avg": rating["benchmark"]["avg"],
        "score": rating["score"],
    }


def detect_focuses(stats, ratings, max_focuses=MAX_FOCUSES):
    """Слабые места по категориям, самое слабое первым.

    Если ниже нормы ничего нет, возвращается одна категория с самым низким
    средним показателем (relative=True), чтобы всегда было что тренировать.
    """

    weak, fallback = [], []
    for category, metrics in CATEGORY_METRICS.items():
        usable = [m for m in metrics if _usable(m, stats, ratings)]
        if not usable:
            continue
        below = [m for m in usable if ratings[m]["level"] == "below"]
        if below:
            weak.append({
                "category": category,
                "relative": False,
                "score": min(ratings[m]["score"] for m in below),
                "reasons": [_reason(m, ratings[m]) for m in below],
            })
        else:
            worst = min(usable, key=lambda m: ratings[m]["score"])
            fallback.append({
                "category": category,
                "relative": True,
                "score": sum(ratings[m]["score"] for m in usable) / len(usable),
                "reasons": [_reason(worst, ratings[worst])],
            })

    weak.sort(key=lambda f: f["score"])
    if weak:
        return weak[:max_focuses]
    fallback.sort(key=lambda f: f["score"])
    return fallback[:1]


def nade_maps(map_stats, limit=3):
    """Ссылки на раскидки для самых частых карт игрока."""

    nades = load_catalog().get("nades") or {}
    known = nades.get("maps", [])
    played = sorted((m for m in map_stats or [] if m.get("map") in known),
                    key=lambda m: m.get("matches") or 0, reverse=True)
    names = [m["map"] for m in played] or known
    by_map = {m["map"]: m for m in played}
    return [
        {"map": name, "url": nades["url"].format(map=name.replace("de_", "")),
         "matches": by_map.get(name, {}).get("matches"),
         "win_rate": by_map.get(name, {}).get("win_rate")}
        for name in names[:limit]
    ]


def training_plan(stats, ratings, map_stats=None):
    """Слабые места вместе с карточками тренировок из каталога."""

    catalog = load_catalog()
    plan = []
    for focus in detect_focuses(stats, ratings):
        category = catalog["categories"].get(focus["category"], {})
        plan.append({
            **focus,
            "score": round(focus["score"], 2),
            "title": category.get("title"),
            "goal": category.get("goal"),
            "items": [i for i in catalog["items"] if i["category"] == focus["category"]],
        })
        if focus["category"] == "utility":
            plan[-1]["nade_maps"] = nade_maps(map_stats)
    return {"site": catalog.get("site"), "focuses": plan}


def describe_for_prompt(plan):
    """Короткое описание плана для ИИ: категория, причины, режимы."""

    lines = []
    for f in plan.get("focuses", []):
        reasons = ", ".join(f"{r['metric']}={r['value']} (норма от {r['p25']})" for r in f["reasons"])
        items = "; ".join(i["title"]["ru"] for i in f["items"])
        mark = "относительно слабее остального" if f["relative"] else "ниже нормы"
        lines.append(f"- {f['title']['ru']} ({mark}: {reasons}). На Cybershoke: {items}.")
    return "\n".join(lines) or "нет"
