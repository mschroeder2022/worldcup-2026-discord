"""ESPN public JSON API adapter.

Unofficial endpoint etiquette: identifying User-Agent, short-TTL response
cache, exponential backoff with jitter, and stale-cache fallback so a flaky
call never crashes a poll loop. All parsing is defensive — missing fields
degrade to empty/None values rather than raising.

Note the standings endpoint lives under /apis/v2/ — the /apis/site/v2/
standings path returns an empty {} for soccer.
"""

from __future__ import annotations

import logging
import random
import re
import time
from datetime import date

import requests

from ..models import (
    Card,
    Goal,
    GroupTable,
    Match,
    MatchStatus,
    MatchSummary,
    StandingRow,
    Team,
    TeamStats,
)
from ..timeutils import parse_iso_utc
from .base import DataProvider, ProviderError

log = logging.getLogger(__name__)

_SITE = "https://site.api.espn.com/apis/site/v2/sports/soccer/{league}"
_STANDINGS = "https://site.api.espn.com/apis/v2/sports/soccer/{league}/standings"
_USER_AGENT = (
    "worldcup-discord-webhook-bot/0.1 (personal, low-volume Discord notifier)"
)

_GOAL_TYPES_PREFIX = ("Goal", "Own Goal", "Penalty - Scored")
# Assist is the final sentence: "Assisted by X." / "Assisted by X with a cross."
# Anchor to the end so names containing periods ("A. Davies") parse whole.
_ASSIST_RE = re.compile(r"Assisted by (.+?)(?: with [^.]+)?\.?\s*$")
_SHOOTOUT_PERIOD = 5  # periods 1-2 regulation, 3-4 extra time, 5 shootout


class EspnProvider(DataProvider):
    def __init__(
        self,
        league: str = "fifa.world",
        cache_ttl: float = 15.0,
        timeout: float = 10.0,
        retries: int = 3,
    ):
        self.league = league
        self.cache_ttl = cache_ttl
        self.timeout = timeout
        self.retries = retries
        self.session = requests.Session()
        self.session.headers["User-Agent"] = _USER_AGENT
        self._cache: dict[str, tuple[float, dict]] = {}

    # ------------------------------------------------------------- HTTP --

    def _get(self, url: str, ttl: float | None = None) -> dict:
        ttl = self.cache_ttl if ttl is None else ttl
        now = time.monotonic()
        hit = self._cache.get(url)
        if hit and now - hit[0] < ttl:
            return hit[1]

        delay = 1.0
        last_err: Exception | None = None
        for attempt in range(self.retries):
            try:
                resp = self.session.get(url, timeout=self.timeout)
                if resp.status_code == 429 or resp.status_code >= 500:
                    raise requests.HTTPError(f"HTTP {resp.status_code}")
                resp.raise_for_status()
                data = resp.json()
                if not isinstance(data, dict):
                    raise ValueError("unexpected non-object JSON")
                self._cache[url] = (time.monotonic(), data)
                return data
            except (requests.RequestException, ValueError) as exc:
                last_err = exc
                if attempt < self.retries - 1:
                    time.sleep(delay + random.uniform(0, 0.5))
                    delay *= 2

        if hit:
            log.warning("ESPN call failed (%s); using stale cache: %s", last_err, url)
            return hit[1]
        raise ProviderError(f"ESPN request failed: {url} ({last_err})")

    # -------------------------------------------------------- interface --

    def get_matches(self, day: date) -> list[Match]:
        url = _SITE.format(league=self.league) + f"/scoreboard?dates={day:%Y%m%d}"
        data = self._get(url)
        stage = _league_stage(data)
        matches = []
        for event in data.get("events") or []:
            match = parse_event(event, stage=stage)
            if match is not None:
                matches.append(match)
        return matches

    def get_summary(self, event_id: str) -> MatchSummary:
        url = _SITE.format(league=self.league) + f"/summary?event={event_id}"
        return parse_summary(self._get(url))

    def get_standings(self) -> list[GroupTable]:
        url = _STANDINGS.format(league=self.league)
        return parse_standings(self._get(url, ttl=max(self.cache_ttl, 60.0)))


# ------------------------------------------------------------- parsing --
# Module-level so they can be unit-tested against fixture dicts.


def _league_stage(scoreboard: dict) -> str:
    try:
        leagues = scoreboard.get("leagues") or []
        return (((leagues[0].get("season") or {}).get("type") or {}).get("name")) or ""
    except (IndexError, AttributeError):
        return ""


def parse_event(event: dict, stage: str = "") -> Match | None:
    try:
        comp = (event.get("competitions") or [{}])[0]
        kickoff = parse_iso_utc(event.get("date") or comp["date"])
    except (KeyError, IndexError, ValueError, TypeError):
        log.warning("Skipping unparseable event: %s", event.get("id"))
        return None

    home = away = None
    for c in comp.get("competitors") or []:
        team = _parse_competitor(c)
        if c.get("homeAway") == "home":
            home = team
        elif c.get("homeAway") == "away":
            away = team
    if home is None or away is None:
        log.warning("Event %s missing home/away competitor", event.get("id"))
        return None

    status_src = (event.get("status") or comp.get("status") or {}).get("type") or {}
    status = MatchStatus(
        state=status_src.get("state", ""),
        name=status_src.get("name", ""),
        detail=status_src.get("detail", "") or status_src.get("shortDetail", ""),
        completed=bool(status_src.get("completed", False)),
    )

    venue = comp.get("venue") or {}
    city = (venue.get("address") or {}).get("city", "")

    return Match(
        event_id=str(event.get("id", "")),
        kickoff_utc=kickoff,
        home=home,
        away=away,
        status=status,
        venue=venue.get("fullName", ""),
        city=city,
        stage=stage,
        broadcasts=_parse_broadcasts(comp),
    )


def _parse_competitor(c: dict) -> Team:
    team = c.get("team") or {}
    return Team(
        id=str(team.get("id", "")),
        name=team.get("displayName") or team.get("name") or "Unknown",
        abbreviation=team.get("abbreviation", ""),
        score=_to_int(c.get("score")),
        shootout_score=_to_int(c.get("shootoutScore")),
        winner=bool(c.get("winner", False)),
    )


def _parse_broadcasts(comp: dict) -> list[str]:
    names: list[str] = []
    for gb in comp.get("geoBroadcasts") or []:
        if (gb.get("lang") or "en") != "en":
            continue
        short = ((gb.get("media") or {}).get("shortName") or "").strip()
        if short and short not in names:
            names.append(short)
    if not names:
        for b in comp.get("broadcasts") or []:
            for n in b.get("names") or []:
                n = (n or "").strip()
                if n and n not in names:
                    names.append(n)
    return names


def parse_summary(data: dict) -> MatchSummary:
    summary = MatchSummary()
    for ev in data.get("keyEvents") or []:
        type_text = ((ev.get("type") or {}).get("text") or "").strip()
        period = _to_int((ev.get("period") or {}).get("number")) or 0
        minute = ((ev.get("clock") or {}).get("displayValue") or "").strip()
        team = ((ev.get("team") or {}).get("displayName") or "").strip()
        text = ev.get("text") or ""
        players = [
            (p.get("athlete") or {}).get("displayName", "").strip()
            for p in ev.get("participants") or []
        ]
        players = [p for p in players if p]

        if any(type_text.startswith(t) for t in _GOAL_TYPES_PREFIX):
            if period >= _SHOOTOUT_PERIOD:
                continue  # shootout kicks are reported via shootoutScore instead
            assist = players[1] if len(players) > 1 else None
            if assist is None:
                m = _ASSIST_RE.search(text)
                assist = m.group(1).strip() if m else None
            summary.goals.append(
                Goal(
                    player=players[0] if players else "Unknown",
                    minute=minute,
                    team=team,
                    assist=assist,
                    own_goal="Own Goal" in type_text or "Own Goal" in text,
                    penalty="Penalty" in type_text,
                    id=str(ev.get("id", "")),
                )
            )
        elif type_text in ("Yellow Card", "Red Card"):
            summary.cards.append(
                Card(
                    player=players[0] if players else "Unknown",
                    minute=minute,
                    team=team,
                    color="yellow" if type_text == "Yellow Card" else "red",
                )
            )

    for t in (data.get("boxscore") or {}).get("teams") or []:
        name = ((t.get("team") or {}).get("displayName") or "").strip()
        stats = {
            s.get("name"): s.get("displayValue") for s in t.get("statistics") or []
        }
        summary.stats.append(
            TeamStats(
                team=name,
                possession_pct=_to_float(stats.get("possessionPct")),
                shots=_to_int(stats.get("totalShots")),
                shots_on_target=_to_int(stats.get("shotsOnTarget")),
            )
        )
    return summary


_STANDING_STAT_ALIASES = {
    "played": ("gamesPlayed",),
    "wins": ("wins",),
    "draws": ("ties", "draws"),
    "losses": ("losses",),
    "goals_for": ("pointsFor", "goalsFor"),
    "goals_against": ("pointsAgainst", "goalsAgainst"),
    "goal_diff": ("pointDifferential", "goalDifferential"),
    "points": ("points",),
    "rank": ("rank",),
}


def parse_standings(data: dict) -> list[GroupTable]:
    groups: list[GroupTable] = []

    def walk(children: list) -> None:
        for child in children or []:
            entries = ((child.get("standings") or {}).get("entries")) or []
            if entries:
                groups.append(_parse_group(child, entries))
            walk(child.get("children") or [])

    walk(data.get("children") or [])
    return groups


def _parse_group(child: dict, entries: list) -> GroupTable:
    rows = []
    for entry in entries:
        team = entry.get("team") or {}
        stats = {s.get("name"): s.get("value") for s in entry.get("stats") or []}

        def stat(field: str) -> int:
            for alias in _STANDING_STAT_ALIASES[field]:
                v = _to_int(stats.get(alias))
                if v is not None:
                    return v
            return 0

        rows.append(
            StandingRow(
                rank=stat("rank") or len(rows) + 1,
                team=team.get("displayName") or team.get("name") or "Unknown",
                abbreviation=team.get("abbreviation", ""),
                played=stat("played"),
                wins=stat("wins"),
                draws=stat("draws"),
                losses=stat("losses"),
                goals_for=stat("goals_for"),
                goals_against=stat("goals_against"),
                goal_diff=stat("goal_diff"),
                points=stat("points"),
            )
        )
    rows.sort(key=lambda r: r.rank)
    return GroupTable(name=child.get("name") or "Group", rows=rows)


def _to_int(value) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _to_float(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
