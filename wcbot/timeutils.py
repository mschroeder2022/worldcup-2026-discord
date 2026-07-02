"""Timezone helpers.

All internal storage and comparison is in UTC; America/Los_Angeles is used
only when rendering user-facing times. zoneinfo handles PDT/PST automatically
(during the 2026 tournament the daily 6am post fires at 6am PDT = 13:00 UTC).
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")
EASTERN = ZoneInfo("America/New_York")


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def today_pacific(now: datetime | None = None) -> date:
    return (now or now_utc()).astimezone(PACIFIC).date()


def fmt_clock(dt: datetime) -> str:
    """'3:00 PM' without a leading zero (portable, no %-I)."""
    return dt.strftime("%I:%M %p").lstrip("0")


def fmt_kickoff(dt_utc: datetime) -> str:
    """Kickoff in both PT and ET, e.g. '12:00 PM PT / 3:00 PM ET'."""
    return (
        f"{fmt_clock(dt_utc.astimezone(PACIFIC))} PT / "
        f"{fmt_clock(dt_utc.astimezone(EASTERN))} ET"
    )


def parse_iso_utc(value: str) -> datetime:
    """Parse ESPN-style timestamps like '2026-06-12T19:00Z' into aware UTC."""
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
