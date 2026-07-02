from datetime import date, datetime, timezone

import pytest

from wcbot.models import Match, MatchStatus, Team
from wcbot.providers.base import DataProvider


class FakeProvider(DataProvider):
    def __init__(self, matches=(), standings=()):
        self.matches = list(matches)
        self.standings = list(standings)

    def get_matches(self, day: date):
        return self.matches

    def get_summary(self, event_id: str):
        raise NotImplementedError

    def get_standings(self):
        return self.standings


class FakePoster:
    def __init__(self):
        self.posts = []

    def post(self, embeds=None, content=None, mention_role_id=None):
        self.posts.append({"embeds": embeds or [], "content": content})
        return True


def make_match(**kwargs) -> Match:
    defaults = dict(
        event_id="760415",
        kickoff_utc=datetime(2026, 6, 12, 19, 0, tzinfo=timezone.utc),
        home=Team(id="203", name="Mexico", abbreviation="MEX", score=2),
        away=Team(id="6644", name="South Africa", abbreviation="RSA", score=0),
        status=MatchStatus(
            state="post", name="STATUS_FULL_TIME", detail="FT", completed=True
        ),
        venue="Estadio Azteca",
        city="Mexico City",
        stage="Group Stage",
        broadcasts=["FOX"],
    )
    defaults.update(kwargs)
    return Match(**defaults)


@pytest.fixture
def match():
    return make_match()
