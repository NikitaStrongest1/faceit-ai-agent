from services.insights import build_insights, map_advice, rate_metrics
from services.stats_service import DEFAULT_BENCHMARKS, compare_metrics, compute_metrics

BENCH = {"source": "default_thresholds", "metrics": DEFAULT_BENCHMARKS}


def sums(**overrides):
    base = {
        "matches": 10, "rounds": 220, "wins": 6, "losses": 4,
        "damage_rounds": 10, "avg_adr": 80,
        "kills": 170, "deaths": 150, "assists": 40, "damage": 17600, "hs_kills": 85,
        "mvps": 20, "double_kills": 20, "triple_kills": 5, "quadro_kills": 1, "penta_kills": 0,
        "first_kills": 20, "entry_count": 37, "entry_wins": 19,
        "one_v_one_count": 10, "one_v_one_wins": 5, "one_v_two_count": 10, "one_v_two_wins": 2,
        "clutch_kills": 10,
        "utility_count": 77, "utility_damage": 1100, "utility_successes": 22, "utility_enemies": 30,
        "flash_count": 55, "flash_successes": 27, "enemies_flashed": 44,
        "sniper_kills": 5, "pistol_kills": 10, "knife_kills": 0, "zeus_kills": 0,
    }
    base.update(overrides)
    return base


def test_compute_metrics_basic():
    m = compute_metrics(sums())
    assert m["win_rate"] == 60.0
    assert m["kd"] == round(170 / 150, 2)
    assert m["kr"] == round(170 / 220, 2)
    assert m["adr"] == 80.0
    assert m["hs_percent"] == 50.0
    assert m["entry_win_rate"] == round(19 / 37 * 100, 2)
    assert m["clutch_1v1"]["win_rate"] == 50.0
    assert m["multikills"]["3k"] == 5


def test_compute_metrics_without_rounds():
    m = compute_metrics(sums(rounds=None, damage_rounds=0, avg_adr=75.5))
    assert m["kr"] is None
    assert m["utility_per_round"] is None
    assert m["adr"] == 75.5


def test_compute_metrics_empty():
    m = compute_metrics({"matches": 0})
    assert m["matches"] == 0
    assert m["kd"] is None
    assert m["win_rate"] is None


def test_rate_metrics_levels():
    r = rate_metrics({"kd": 1.5, "adr": 60, "hs_percent": 50}, DEFAULT_BENCHMARKS)
    assert r["kd"]["level"] == "above"
    assert r["adr"]["level"] == "below"
    assert r["hs_percent"]["level"] == "normal"


def labels(items):
    return {i["id"] for i in items}


def test_rule_damage_without_kills():
    stats = compute_metrics(sums(kills=130, hs_kills=65, damage=20000))  # высокий ADR, K/R ~0.59
    result = build_insights(stats, BENCH)
    assert "damage_no_kills" in labels(result["weaknesses"])


def test_rule_risky_entry_and_low_hs():
    stats = compute_metrics(sums(entry_count=60, entry_wins=20, hs_kills=50))
    result = build_insights(stats, BENCH)
    assert {"risky_entry", "low_hs"} <= labels(result["weaknesses"])


def test_rule_strong_entry_and_support():
    stats = compute_metrics(sums(entry_count=60, entry_wins=40, flash_count=100, enemies_flashed=80))
    result = build_insights(stats, BENCH)
    assert {"strong_entry", "good_support"} <= labels(result["strengths"])


def test_rule_low_utility():
    stats = compute_metrics(sums(utility_count=30, utility_damage=300))
    result = build_insights(stats, BENCH)
    weak_ids = labels(result["weaknesses"])
    assert "low_utility" in weak_ids


def test_rule_awp_role():
    stats = compute_metrics(sums(sniper_kills=80))
    result = build_insights(stats, BENCH)
    assert labels(result["roles"]) == {"awp_role"}


def test_rule_clutch_needs_attempts():
    few = compute_metrics(sums(one_v_one_count=2, one_v_one_wins=2))
    assert "strong_clutch" not in labels(build_insights(few, BENCH)["strengths"])
    many = compute_metrics(sums(one_v_one_count=10, one_v_one_wins=8))
    assert "strong_clutch" in labels(build_insights(many, BENCH)["strengths"])


def test_always_three_growth_areas():
    stats = compute_metrics(sums())
    result = build_insights(stats, BENCH)
    assert len(result["weaknesses"]) == 3


def test_not_enough_matches():
    result = build_insights(compute_metrics(sums(matches=2)), BENCH)
    assert result["enough_data"] is False
    assert result["strengths"] == []


def test_map_advice_gap():
    maps = [
        {"map": "de_mirage", "matches": 10, "win_rate": 70.0, "kd": 1.3, "adr": 90},
        {"map": "de_nuke", "matches": 5, "win_rate": 20.0, "kd": 0.8, "adr": 70},
        {"map": "de_dust2", "matches": 2, "win_rate": 0.0, "kd": 0.5, "adr": 50},
    ]
    advice = map_advice(maps)
    assert advice["big_gap"] is True
    assert advice["pick"][0]["map"] == "de_mirage"
    assert advice["ban"][0]["map"] == "de_nuke"   # dust2 отброшен: мало матчей


def test_compare_metrics_direction():
    rows = {r["metric"]: r for r in compare_metrics(
        {"kd": 1.2, "deaths_per_round": 0.6, "matches": 10},
        {"kd": 1.0, "deaths_per_round": 0.7, "matches": 20},
    )}
    assert rows["kd"]["better"] == "a"
    assert rows["deaths_per_round"]["better"] == "a"
    assert rows["matches"]["better"] is None
