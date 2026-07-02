from conftest import make_match

from wcbot.embeds import (
    daily_results_embed,
    daily_schedule_embed,
    rest_day_embed,
    result_label,
    result_line,
)
from wcbot.models import MatchStatus, Team


def test_daily_schedule_embed_fields(match):
    embed = daily_schedule_embed(
        [match],
        match.kickoff_utc.date(),
        team_groups={"Mexico": "Group A"},
        overrides={},
    )
    assert len(embed["fields"]) == 1
    field = embed["fields"][0]
    assert "Mexico vs" in field["name"]
    assert "🇲🇽" in field["name"]
    assert "12:00 PM PT / 3:00 PM ET" in field["value"]
    assert "Estadio Azteca — Mexico City" in field["value"]
    assert "Group A" in field["value"]
    assert "FOX" in field["value"]


def test_daily_schedule_broadcast_override_and_tbd(match):
    no_tv = make_match(broadcasts=[])
    embed = daily_schedule_embed([no_tv], no_tv.kickoff_utc.date())
    assert "📺 TBD" in embed["fields"][0]["value"]
    embed = daily_schedule_embed(
        [no_tv], no_tv.kickoff_utc.date(), overrides={no_tv.event_id: "FS1"}
    )
    assert "📺 FS1" in embed["fields"][0]["value"]


def test_rest_day_embed(match):
    embed = rest_day_embed(match.kickoff_utc.date())
    assert "rest day" in embed["description"].lower()


def test_result_label_ft(match):
    assert result_label(match) == "FT"


def test_result_label_aet():
    m = make_match(
        status=MatchStatus("post", "STATUS_FULL_TIME", detail="FT-AET", completed=True)
    )
    assert result_label(m) == "AET"


def test_result_label_pens():
    m = make_match(
        home=Team("1", "Argentina", "ARG", score=1, shootout_score=4),
        away=Team("2", "France", "FRA", score=1, shootout_score=3),
        status=MatchStatus("post", "STATUS_FULL_TIME", detail="FT-Pens", completed=True),
    )
    assert result_label(m) == "Pens"


# ----------------------------------------------------------- results post --


def test_daily_results_embed_final_score(match):
    embed = daily_results_embed([match], match.kickoff_utc.date())
    assert "Results" in embed["title"]
    assert len(embed["fields"]) == 1
    field = embed["fields"][0]
    assert "Mexico vs" in field["name"]
    assert "2–0" in field["value"]
    assert "FT" in field["value"]


def test_result_line_pens_shows_shootout_score():
    m = make_match(
        home=Team("1", "Argentina", "ARG", score=1, shootout_score=4),
        away=Team("2", "France", "FRA", score=1, shootout_score=3),
        status=MatchStatus("post", "STATUS_FULL_TIME", detail="FT-Pens", completed=True),
    )
    line = result_line(m)
    assert "1–1" in line
    assert "Pens 4–3" in line


def test_result_line_live_match():
    m = make_match(status=MatchStatus("in", "STATUS_IN_PROGRESS", detail="63'"))
    line = result_line(m)
    assert "LIVE" in line
    assert "63'" in line


def test_result_line_not_started():
    m = make_match(
        home=Team("203", "Mexico", "MEX", score=None),
        away=Team("6644", "South Africa", "RSA", score=None),
        status=MatchStatus("pre", "STATUS_SCHEDULED"),
    )
    line = result_line(m)
    assert "not started" in line
    assert "PT / " in line
