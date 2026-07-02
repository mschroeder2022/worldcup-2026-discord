"""Provider-agnostic domain models.

Everything downstream of the DataProvider (embeds, daily, state) works
only with these types, so the data source can be swapped without touching
formatting code.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Team:
    id: str
    name: str
    abbreviation: str
    score: Optional[int] = None
    shootout_score: Optional[int] = None
    winner: bool = False


@dataclass
class MatchStatus:
    state: str  # "pre" | "in" | "post"
    name: str  # e.g. "STATUS_HALFTIME", "STATUS_FULL_TIME"
    detail: str = ""  # e.g. "FT", "FT-Pens"
    completed: bool = False  # True only for matches actually played to a result


@dataclass
class Match:
    event_id: str
    kickoff_utc: datetime
    home: Team
    away: Team
    status: MatchStatus
    venue: str = ""
    city: str = ""
    stage: str = ""  # e.g. "Group Stage", "Round of 32"
    broadcasts: list[str] = field(default_factory=list)


@dataclass
class Goal:
    player: str
    minute: str  # display minute, e.g. "45'+2'"
    team: str  # team display name
    assist: Optional[str] = None
    own_goal: bool = False
    penalty: bool = False
    id: str = ""  # provider play id, used for goal-alert dedup


@dataclass
class Card:
    player: str
    minute: str
    team: str
    color: str  # "yellow" | "red"


@dataclass
class TeamStats:
    team: str  # team display name
    possession_pct: Optional[float] = None
    shots: Optional[int] = None
    shots_on_target: Optional[int] = None


@dataclass
class MatchSummary:
    goals: list[Goal] = field(default_factory=list)
    cards: list[Card] = field(default_factory=list)
    stats: list[TeamStats] = field(default_factory=list)


@dataclass
class StandingRow:
    rank: int
    team: str
    abbreviation: str
    played: int
    wins: int
    draws: int
    losses: int
    goals_for: int
    goals_against: int
    goal_diff: int
    points: int


@dataclass
class GroupTable:
    name: str  # e.g. "Group A"
    rows: list[StandingRow] = field(default_factory=list)

    def has_team(self, *names: str) -> bool:
        known = {r.team for r in self.rows} | {r.abbreviation for r in self.rows}
        return any(n in known for n in names if n)
