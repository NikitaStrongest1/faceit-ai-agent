from services.faceit_import import get_stat, parse_match


def test_parse_match_reads_all_fields(match_fixture):
    parsed = parse_match(
        match_fixture["match_stats"],
        match_fixture["player_id"],
        match_fixture["history_item"],
    )

    match, stats = parsed["match"], parsed["stats"]

    assert match["map_name"] == "de_ancient"
    assert match["rounds_played"] == 20
    assert {match["team1_score"], match["team2_score"]} == {13, 7}
    assert match["finished_at"].year == 2026
    assert match["game_mode"] == "5v5"

    assert stats["kills"] == 20
    assert stats["hs_kills"] == 9
    assert stats["hs_percent"] == 45.0   # «Headshots %», а не «Headshots»
    assert stats["sniper_kills"] == 6
    assert stats["kr"] == 1.0
    assert stats["one_v_two_count"] is not None
    assert stats["win"] is False
    assert match["winner"] != str(stats["player_team_number"])


def test_parse_match_unknown_player(match_fixture):
    assert parse_match(match_fixture["match_stats"], "nobody", {}) is None


def test_parse_match_empty():
    assert parse_match({}, "x") is None
    assert parse_match(None, "x") is None


def test_get_stat_prefers_exact_name():
    stats = {"Headshots": "9", "Headshots %": "45"}
    assert get_stat(stats, "Headshots") == "9"
    assert get_stat(stats, "Headshots %") == "45"
    assert get_stat({"1v1Count": "3"}, "1v1 Count") == "3"
    assert get_stat({"Kills": "-"}, "Kills") is None
