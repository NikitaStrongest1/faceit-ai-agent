"""Сильные и слабые стороны игрока по правилам.

Правила лежат в одном списке RULES: показатель, условие, ярлык, совет.
Работают без ИИ; ИИ-ассистент получает их результат как вход.
"""

from dataclasses import dataclass
from typing import Callable

from services.training import training_plan


ABOVE = "above"
NORMAL = "normal"
BELOW = "below"

MIN_MATCHES = 5          # меньше матчей — выводы ненадёжны
MIN_CLUTCH_ATTEMPTS = 5
MAP_MIN_MATCHES = 3
MAP_GAP_WIN_RATE = 20.0  # разница win rate между лучшей и худшей картой, %
MAP_GAP_KD = 0.25

# Человеческие названия показателей
METRIC_NAMES = {
    "kd": "K/D",
    "kr": "убийств за раунд (K/R)",
    "adr": "ADR",
    "hs_percent": "HS%",
    "win_rate": "Win rate",
    "entry_rate": "частота entry",
    "entry_win_rate": "успешность entry",
    "first_kills_per_round": "первых убийств за раунд",
    "clutch_1v1_win_rate": "клатчи 1v1",
    "clutch_1v2_win_rate": "клатчи 1v2",
    "utility_per_round": "гранат за раунд",
    "utility_damage_per_round": "урон гранатами за раунд",
    "utility_success_rate": "успешность гранат",
    "flashes_per_round": "флешек за раунд",
    "flash_success_rate": "успешность флешек",
    "enemies_flashed_per_round": "ослеплённых врагов за раунд",
    "sniper_kill_share": "доля убийств со снайперки",
    "pistol_kills_per_round": "убийств с пистолетов за раунд",
    "multikills_per_round": "мультикиллы за раунд",
}


def rate_metrics(stats, benchmarks):
    """Оценка каждого показателя: выше нормы / норма / ниже нормы."""

    ratings = {}
    for metric, bench in benchmarks.items():
        value = stats.get(metric)
        if value is None:
            continue

        p25, avg, p75 = bench["p25"], bench["avg"], bench["p75"]
        spread = (p75 - p25) or 1

        if value > p75:
            level = ABOVE
        elif value < p25:
            level = BELOW
        else:
            level = NORMAL

        ratings[metric] = {
            "value": value,
            "level": level,
            "score": round((value - avg) / spread, 2),
            "benchmark": bench,
            "name": METRIC_NAMES.get(metric, metric),
        }
    return ratings


@dataclass
class Rule:
    id: str
    kind: str          # strength | weakness | role
    label: str
    advice: str
    metrics: tuple     # по каким показателям сортировать
    condition: Callable


def _level(ratings, metric):
    return ratings.get(metric, {}).get("level")


def _clutch_attempts(stats, key):
    return (stats.get(key) or {}).get("count") or 0


RULES = [
    Rule(
        "strong_entry", "strength", "Сильный entry-игрок",
        "Часто открываешь раунд и выигрываешь первые дуэли. Держи эту роль, "
        "договаривайся с командой о трейдах за тобой.",
        ("entry_rate", "entry_win_rate"),
        lambda s, r: _level(r, "entry_rate") == ABOVE and _level(r, "entry_win_rate") in (ABOVE, NORMAL)
        and (s.get("entry_win_rate") or 0) >= 50,
    ),
    Rule(
        "risky_entry", "weakness", "Слишком рискованные выходы",
        "Много пытаешься открыть раунд, но проигрываешь первую дуэль. Выходи "
        "после флешки тиммейта или в паре, чаще играй от трейда.",
        ("entry_win_rate",),
        lambda s, r: _level(r, "entry_rate") in (ABOVE, NORMAL) and _level(r, "entry_win_rate") == BELOW,
    ),
    Rule(
        "damage_no_kills", "weakness", "Много урона без добиваний",
        "ADR высокий, а убийств за раунд мало: противников часто не добиваешь. "
        "Подтяни стрельбу и контроль отдачи, доигрывай раненых.",
        ("kr",),
        lambda s, r: _level(r, "adr") in (ABOVE, NORMAL) and _level(r, "kr") == BELOW,
    ),
    Rule(
        "low_hs", "weakness", "Низкий процент попаданий в голову",
        "Работай над прицелом на уровне головы: тренировка префайров и "
        "кроссхейр-плейсмента на aim-картах.",
        ("hs_percent",),
        lambda s, r: _level(r, "hs_percent") == BELOW,
    ),
    Rule(
        "high_hs", "strength", "Точный прицел",
        "Высокий процент хедшотов: прицел на уровне головы поставлен хорошо.",
        ("hs_percent",),
        lambda s, r: _level(r, "hs_percent") == ABOVE,
    ),
    Rule(
        "low_utility", "weakness", "Мало используешь гранаты",
        "Мало гранат за раунд и мало урона ими. Выучи 2–3 раскидки на каждую "
        "свою позицию и покупай полный набор, когда есть деньги.",
        ("utility_per_round", "utility_damage_per_round"),
        lambda s, r: _level(r, "utility_per_round") == BELOW
        and _level(r, "utility_damage_per_round") in (BELOW, NORMAL),
    ),
    Rule(
        "utility_damage", "strength", "Сильные гранаты",
        "Наносишь много урона гранатами, хорошо используешь молотовы и HE.",
        ("utility_damage_per_round",),
        lambda s, r: _level(r, "utility_damage_per_round") == ABOVE,
    ),
    Rule(
        "good_support", "strength", "Хорошая поддержка",
        "Много флешек и много ослеплённых врагов: ты хорошо помогаешь команде заходить.",
        ("flashes_per_round", "enemies_flashed_per_round"),
        lambda s, r: _level(r, "flashes_per_round") == ABOVE
        and _level(r, "enemies_flashed_per_round") in (ABOVE, NORMAL),
    ),
    Rule(
        "bad_flashes", "weakness", "Флешки слепят своих или неэффективны",
        "Флешек бросаешь достаточно, но успешных мало. Проверь лайнапы, "
        "кидай поп-флешки и предупреждай команду.",
        ("flash_success_rate",),
        lambda s, r: _level(r, "flashes_per_round") in (ABOVE, NORMAL)
        and _level(r, "flash_success_rate") == BELOW,
    ),
    Rule(
        "strong_clutch", "strength", "Сильный клатчер",
        "Хорошо выигрываешь раунды в меньшинстве. Не спеши в клатчах, это работает.",
        ("clutch_1v1_win_rate", "clutch_1v2_win_rate"),
        lambda s, r: (
            _clutch_attempts(s, "clutch_1v1") >= MIN_CLUTCH_ATTEMPTS
            and _level(r, "clutch_1v1_win_rate") == ABOVE
        ) or (
            _clutch_attempts(s, "clutch_1v2") >= MIN_CLUTCH_ATTEMPTS
            and _level(r, "clutch_1v2_win_rate") == ABOVE
        ),
    ),
    Rule(
        "weak_clutch", "weakness", "Проигрываешь клатчи",
        "В клатчах результат ниже нормы. Используй время, звук и изоляцию "
        "дуэлей, не выходи на двоих сразу.",
        ("clutch_1v1_win_rate",),
        lambda s, r: _clutch_attempts(s, "clutch_1v1") >= MIN_CLUTCH_ATTEMPTS
        and _level(r, "clutch_1v1_win_rate") == BELOW,
    ),
    Rule(
        "high_kd", "strength", "Выигрываешь дуэли",
        "K/D выше нормы для твоего уровня.",
        ("kd",),
        lambda s, r: _level(r, "kd") == ABOVE,
    ),
    Rule(
        "low_kd", "weakness", "Часто умираешь",
        "K/D ниже нормы. Меньше пиков без информации, играй от позиции и трейдов.",
        ("kd",),
        lambda s, r: _level(r, "kd") == BELOW,
    ),
    Rule(
        "high_adr", "strength", "Высокий урон",
        "Средний урон за раунд выше нормы, ты стабильно влияешь на раунды.",
        ("adr",),
        lambda s, r: _level(r, "adr") == ABOVE,
    ),
    Rule(
        "multikills", "strength", "Много мультикиллов",
        "Часто берёшь несколько убийств за раунд.",
        ("multikills_per_round",),
        lambda s, r: _level(r, "multikills_per_round") == ABOVE,
    ),
    Rule(
        "awp_role", "role", "Основная роль AWP",
        "Большая доля убийств со снайперки: ты основной AWP команды.",
        ("sniper_kill_share",),
        lambda s, r: (s.get("sniper_kill_share") or 0) >= 30,
    ),
]


def _rule_weight(rule, ratings):
    scores = [abs(ratings[m]["score"]) for m in rule.metrics if m in ratings]
    return max(scores) if scores else 0


def map_advice(map_stats):
    """Советы по картам: что брать, что банить, есть ли большой разрыв."""

    maps = [m for m in map_stats if (m.get("matches") or 0) >= MAP_MIN_MATCHES
            and m.get("win_rate") is not None]
    if len(maps) < 2:
        return {
            "enough_data": False,
            "note": f"Нужно хотя бы 2 карты по {MAP_MIN_MATCHES}+ матча.",
            "pick": [], "ban": [], "big_gap": False,
        }

    def score(m):
        return (m["win_rate"] or 0) / 100 + (m.get("kd") or 0)

    ordered = sorted(maps, key=score, reverse=True)
    best, worst = ordered[0], ordered[-1]

    big_gap = (best["win_rate"] - worst["win_rate"] >= MAP_GAP_WIN_RATE
               or (best.get("kd") or 0) - (worst.get("kd") or 0) >= MAP_GAP_KD)

    def short(m):
        return {k: m.get(k) for k in ("map", "matches", "win_rate", "kd", "adr")}

    return {
        "enough_data": True,
        "pick": [short(m) for m in ordered[:2]],
        "ban": [short(worst)],
        "big_gap": big_gap,
        "note": (
            f"Сильные и слабые карты: лучше всего {best['map']}, хуже всего {worst['map']}. "
            f"Бери {best['map']}, баннь {worst['map']}."
            if big_gap else "Результат по картам ровный, большого разрыва нет."
        ),
    }


def build_insights(stats, benchmarks, map_stats=None, top_n=3):
    """Главная функция: 3 сильные стороны, 3 зоны роста, роль, советы по картам."""

    if (stats.get("matches") or 0) < MIN_MATCHES:
        return {
            "enough_data": False,
            "note": f"Нужно хотя бы {MIN_MATCHES} матчей по выбранному фильтру.",
            "strengths": [], "weaknesses": [], "roles": [],
            "ratings": {}, "maps": map_advice(map_stats or []),
            "training": {"focuses": []},
        }

    ratings = rate_metrics(stats, benchmarks["metrics"])

    triggered = []
    for rule in RULES:
        try:
            ok = rule.condition(stats, ratings)
        except (TypeError, KeyError):
            ok = False
        if ok:
            triggered.append({
                "id": rule.id,
                "kind": rule.kind,
                "label": rule.label,
                "advice": rule.advice,
                "metrics": {m: ratings[m]["value"] for m in rule.metrics if m in ratings},
                "weight": _rule_weight(rule, ratings),
            })

    def top(kind):
        items = sorted((t for t in triggered if t["kind"] == kind),
                       key=lambda t: t["weight"], reverse=True)
        return items[:top_n]

    weaknesses = top("weakness")

    # Правила не нашли слабых мест: берём относительно слабые показатели,
    # чтобы у игрока всегда были зоны роста
    if len(weaknesses) < top_n:
        used = {m for w in weaknesses for m in w["metrics"]}
        candidates = sorted(
            (item for metric, item in ratings.items()
             if metric not in used and metric != "sniper_kill_share"),
            key=lambda item: item["score"],
        )
        for item in candidates[: top_n - len(weaknesses)]:
            metric = next(m for m, r in ratings.items() if r is item)
            weaknesses.append({
                "id": f"relative_{metric}",
                "kind": "weakness",
                "label": f"Относительно слабее: {item['name']}",
                "advice": "Явных проблем нет, но этот показатель у тебя ниже "
                          "остальных относительно нормы уровня. С него проще всего "
                          "начать рост.",
                "metrics": {metric: item["value"]},
                "weight": abs(item["score"]),
                "relative": True,
            })

    return {
        "enough_data": True,
        "benchmark_source": benchmarks.get("source"),
        "strengths": top("strength"),
        "weaknesses": weaknesses,
        "roles": [t for t in triggered if t["kind"] == "role"],
        "ratings": ratings,
        "maps": map_advice(map_stats or []),
        "training": training_plan(stats, ratings, map_stats),
    }
