"""Parser tests against fixture dicts shaped like real ESPN responses."""

from wcbot.providers.espn import parse_event, parse_standings, parse_summary

SCOREBOARD_EVENT = {
    "id": "760416",
    "date": "2026-06-12T19:00Z",
    "status": {
        "type": {
            "id": "1",
            "name": "STATUS_SCHEDULED",
            "state": "pre",
            "completed": False,
            "detail": "Fri, June 12th at 3:00 PM EDT",
        }
    },
    "competitions": [
        {
            "venue": {"fullName": "BMO Field", "address": {"city": "Toronto"}},
            "competitors": [
                {
                    "homeAway": "home",
                    "score": "0",
                    "team": {"id": "211", "displayName": "Canada", "abbreviation": "CAN"},
                },
                {
                    "homeAway": "away",
                    "score": "0",
                    "team": {
                        "id": "2949",
                        "displayName": "Bosnia-Herzegovina",
                        "abbreviation": "BIH",
                    },
                },
            ],
            "geoBroadcasts": [
                {"lang": "en", "media": {"shortName": "FOX"}},
                {"lang": "es", "media": {"shortName": "Tele"}},
            ],
        }
    ],
}


def test_parse_event():
    m = parse_event(SCOREBOARD_EVENT, stage="Group Stage")
    assert m.event_id == "760416"
    assert m.kickoff_utc.isoformat() == "2026-06-12T19:00:00+00:00"
    assert m.home.name == "Canada" and m.away.abbreviation == "BIH"
    assert m.status.state == "pre" and not m.status.completed
    assert m.venue == "BMO Field" and m.city == "Toronto"
    assert m.broadcasts == ["FOX"]  # Spanish feed filtered out


def test_parse_event_garbage_returns_none():
    assert parse_event({"id": "x"}) is None
    assert parse_event({}) is None


SUMMARY = {
    "keyEvents": [
        {
            "id": "49483413",
            "type": {"text": "Goal"},
            "clock": {"displayValue": "9'"},
            "period": {"number": 1},
            "team": {"displayName": "Mexico"},
            "participants": [
                {"athlete": {"displayName": "Julián Quiñones"}},
                {"athlete": {"displayName": "Érik Lira"}},
            ],
            "text": "Goal! ... Assisted by Érik Lira.",
        },
        {
            # goal with no assist data anywhere -> assist stays None
            "id": "2",
            "type": {"text": "Goal - Header"},
            "clock": {"displayValue": "67'"},
            "period": {"number": 2},
            "team": {"displayName": "Mexico"},
            "participants": [{"athlete": {"displayName": "Raúl Jiménez"}}],
        },
        {
            # shootout kick must NOT be counted as a goal
            "id": "3",
            "type": {"text": "Penalty - Scored"},
            "clock": {"displayValue": "120'"},
            "period": {"number": 5},
            "team": {"displayName": "Mexico"},
            "participants": [{"athlete": {"displayName": "Someone"}}],
        },
        {
            "id": "4",
            "type": {"text": "Yellow Card"},
            "clock": {"displayValue": "17'"},
            "period": {"number": 1},
            "team": {"displayName": "South Africa"},
            "participants": [{"athlete": {"displayName": "Teboho Mokoena"}}],
        },
        {
            "id": "5",
            "type": {"text": "Substitution"},
            "clock": {"displayValue": "60'"},
            "period": {"number": 2},
            "team": {"displayName": "Mexico"},
        },
    ],
    "boxscore": {
        "teams": [
            {
                "team": {"displayName": "Mexico"},
                "statistics": [
                    {"name": "possessionPct", "displayValue": "60.5"},
                    {"name": "totalShots", "displayValue": "16"},
                    {"name": "shotsOnTarget", "displayValue": "4"},
                ],
            }
        ]
    },
}


def test_parse_summary():
    s = parse_summary(SUMMARY)
    assert [g.player for g in s.goals] == ["Julián Quiñones", "Raúl Jiménez"]
    assert s.goals[0].assist == "Érik Lira"
    assert s.goals[1].assist is None  # rendered as "assist: —" downstream
    assert [c.color for c in s.cards] == ["yellow"]
    assert s.stats[0].possession_pct == 60.5
    assert s.stats[0].shots == 16


def test_parse_summary_assist_from_text_fallback():
    s = parse_summary(
        {
            "keyEvents": [
                {
                    "id": "9",
                    "type": {"text": "Goal"},
                    "clock": {"displayValue": "12'"},
                    "period": {"number": 1},
                    "team": {"displayName": "Canada"},
                    "participants": [{"athlete": {"displayName": "J. David"}}],
                    "text": "Goal! Canada 1, X 0. J. David scores. Assisted by A. Davies with a cross.",
                }
            ]
        }
    )
    assert s.goals[0].assist == "A. Davies"


STANDINGS = {
    "children": [
        {
            "name": "Group A",
            "standings": {
                "entries": [
                    {
                        "team": {"displayName": "Mexico", "abbreviation": "MEX"},
                        "stats": [
                            {"name": "gamesPlayed", "value": 1.0},
                            {"name": "wins", "value": 1.0},
                            {"name": "ties", "value": 0.0},
                            {"name": "losses", "value": 0.0},
                            {"name": "pointsFor", "value": 2.0},
                            {"name": "pointsAgainst", "value": 0.0},
                            {"name": "pointDifferential", "value": 2.0},
                            {"name": "points", "value": 3.0},
                            {"name": "rank", "value": 1.0},
                        ],
                    }
                ]
            },
        }
    ]
}


def test_parse_standings():
    groups = parse_standings(STANDINGS)
    assert len(groups) == 1
    g = groups[0]
    assert g.name == "Group A"
    row = g.rows[0]
    assert (row.team, row.played, row.wins, row.points) == ("Mexico", 1, 1, 3)
    assert (row.goals_for, row.goals_against, row.goal_diff) == (2, 0, 2)
    assert g.has_team("Mexico") and g.has_team("MEX") and not g.has_team("Brazil")


def test_parse_standings_empty_response():
    assert parse_standings({}) == []
