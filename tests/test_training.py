import json

from services import ai_tools
from services.ai_analysis import build_prompt
from services.insights import rate_metrics
from services.stats_service import DEFAULT_BENCHMARKS
from services.training import detect_focuses, load_catalog, nade_maps, training_plan

NORMAL = {m: b["avg"] for m, b in DEFAULT_BENCHMARKS.items()}


def focuses(**overrides):
    stats = {**NORMAL, "clutch_1v1": {"count": 10}, "clutch_1v2": {"count": 10}, **overrides}
    return detect_focuses(stats, rate_metrics(stats, DEFAULT_BENCHMARKS))


def categories(result):
    return [f["category"] for f in result]


def test_weak_duels():
    result = focuses(kd=0.7)
    assert categories(result) == ["duels"]
    assert result[0]["relative"] is False
    assert result[0]["reasons"][0]["metric"] == "kd"


def test_weakest_first():
    result = focuses(hs_percent=40.0, clutch_1v1_win_rate=10.0, utility_damage_per_match=2.0)
    assert categories(result) == ["clutch", "utility", "duels"]


def test_entry_and_pistols():
    assert categories(focuses(entry_win_rate=30.0)) == ["entry"]
    assert categories(focuses(pistol_kills_per_round=0.05)) == ["pistols"]


def test_clutch_needs_attempts():
    stats = {**NORMAL, "clutch_1v1_win_rate": 0.0, "clutch_1v1": {"count": 2},
             "clutch_1v2_win_rate": 20.0, "clutch_1v2": {"count": 2}}
    assert "clutch" not in categories(detect_focuses(stats, rate_metrics(stats, DEFAULT_BENCHMARKS)))


def test_no_weakness_gives_one_relative_focus():
    result = focuses(kd=1.1)
    assert len(result) == 1
    assert result[0]["relative"] is True


def test_catalog_covers_every_category():
    catalog = load_catalog()
    for category in catalog["categories"]:
        assert any(i["category"] == category for i in catalog["items"]), category
    for item in catalog["items"]:
        assert item["category"] in catalog["categories"]
        assert set(item["title"]) == {"ru", "en"}


def test_plan_has_cards_and_nade_maps():
    stats = {**NORMAL, "utility_per_match": 0.1}
    maps = [{"map": "de_nuke", "matches": 3}, {"map": "de_mirage", "matches": 9},
            {"map": "de_train", "matches": 20}]
    plan = training_plan(stats, rate_metrics(stats, DEFAULT_BENCHMARKS), maps)
    focus = plan["focuses"][0]
    assert focus["category"] == "utility"
    assert focus["items"][0]["id"] == "nade_guide"
    assert [m["map"] for m in focus["nade_maps"]] == ["de_mirage", "de_nuke"]
    assert focus["nade_maps"][0]["url"] == "https://cs2nades.gg/map/mirage"


def test_nade_maps_without_stats():
    assert len(nade_maps([])) == 3


def test_prompt_mentions_training():
    stats = {**NORMAL, "kd": 0.7}
    plan = training_plan(stats, rate_metrics(stats, DEFAULT_BENCHMARKS))
    prompt = build_prompt({"filter": {"nickname": "t"}}, {"training": plan}, [])
    assert "Дуэли и аим" in prompt and "Deathmatch" in prompt


def test_tool_definitions_and_errors(monkeypatch):
    names = {t["name"] for t in ai_tools.tool_definitions()}
    assert names == {"get_player_stats", "get_map_stats", "compare_periods",
                     "get_recent_matches", "get_match"}

    monkeypatch.setattr(ai_tools.stats, "get_stats", lambda f: {"kd": 1.2, "secret": 1, "matches": 5})
    out = json.loads(ai_tools.run_tool("get_player_stats", '{"nickname": "x", "last_n": 5}'))
    assert out["kd"] == 1.2 and "secret" not in out

    def missing(f):
        raise ai_tools.stats.PlayerNotInDatabaseError("x")

    monkeypatch.setattr(ai_tools.stats, "get_stats", missing)
    assert "error" in json.loads(ai_tools.run_tool("get_player_stats", '{"nickname": "x"}'))
    assert "error" in json.loads(ai_tools.run_tool("nope", "{}"))


def test_structured_report(monkeypatch):
    from services import ai_analysis

    report = {
        "score": 7, "verdict": "Хорошо", "answer": "", "strengths": [],
        "weaknesses": [{"title": "Клатчи", "metric": "clutch_1v1_win_rate",
                        "problem": "36%", "tips": ["Меняй позицию"]}],
        "maps": {"pick": ["de_mirage"], "ban": [], "note": ""},
        "training": [{"category": "clutch", "minutes": 15, "focus": "тайминги"}],
        "plan": ["Играть Mirage"],
    }
    seen = {}

    def fake_call(model, prompt, instructions, tools=False, schema=None):
        seen["schema"] = schema
        return json.dumps(report, ensure_ascii=False)

    monkeypatch.setattr(ai_analysis, "_call_openai", fake_call)
    monkeypatch.setattr(ai_analysis, "_cache_set", lambda key, text: None)
    result = ai_analysis.get_ai_advice({"filter": {}}, {}, [], use_cache=False)
    assert seen["schema"] is ai_analysis.REPORT_SCHEMA
    assert result["report"]["score"] == 7
    assert result["advice"].startswith("**7/10.** Хорошо")
    assert "1. Играть Mirage" in result["advice"]


def test_old_text_cache_still_works(monkeypatch):
    from services import ai_analysis

    monkeypatch.setattr(ai_analysis, "_cache_get", lambda key: ("просто текст", None))
    result = ai_analysis.get_ai_advice({"filter": {}}, {}, [])
    assert result["report"] is None and result["advice"] == "просто текст"


def test_prompt_context_and_relevance():
    stats = {**NORMAL, "filter": {"nickname": "t"}, "utility_damage_per_match": 120.0}
    ins = {"ratings": rate_metrics(stats, DEFAULT_BENCHMARKS), "training": {"focuses": []}}
    context = {"profile": {"skill_level": 9, "current_elo": 1900},
               "form": {"kd": 1.3, "win_rate": 70.0},
               "recent": [{"map": "de_nuke", "result": "WIN", "kills": 25}]}
    full = build_prompt(stats, ins, [], context=context)
    assert "уровень 9, ELO 1900" in full
    assert '"last10": 1.3' in full and "de_nuke" in full
    assert '"utility_damage_per_match": 120.0' in full
    assert "полный разбор" in full

    asked = build_prompt(stats, ins, [], question="Как на Nuke?", context=context)
    assert "<question>\nКак на Nuke?\n</question>" in asked
    assert "только то, что относится к вопросу" in asked


def test_grenades_per_match():
    from services.stats_service import compute_metrics

    m = compute_metrics({"matches": 2, "rounds": 44, "utility_count": 16, "utility_damage": 220,
                         "flash_count": 10, "enemies_flashed": 8})
    assert m["utility_per_match"] == 8.0
    assert m["utility_damage_per_match"] == 110.0
    assert m["flashes_per_match"] == 5.0 and m["enemies_flashed_per_match"] == 4.0
