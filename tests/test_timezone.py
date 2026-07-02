"""The daily post is configured at 06:00 America/Los_Angeles. During the
tournament (June–July 2026) that zone observes PDT (UTC-7), so the "6am PST"
post actually fires at 06:00 PDT = 13:00 UTC. In winter it would be PST
(UTC-8) = 14:00 UTC. zoneinfo + APScheduler must both resolve this."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from apscheduler.triggers.cron import CronTrigger

from wcbot.timeutils import PACIFIC, fmt_kickoff

UTC = timezone.utc


def test_six_am_pacific_is_pdt_during_tournament():
    six_am = datetime(2026, 6, 15, 6, 0, tzinfo=PACIFIC)
    assert six_am.utcoffset() == timedelta(hours=-7)  # PDT
    assert six_am.tzname() == "PDT"
    assert six_am.astimezone(UTC) == datetime(2026, 6, 15, 13, 0, tzinfo=UTC)


def test_six_am_pacific_is_pst_in_winter():
    six_am = datetime(2026, 1, 15, 6, 0, tzinfo=PACIFIC)
    assert six_am.utcoffset() == timedelta(hours=-8)  # PST
    assert six_am.astimezone(UTC) == datetime(2026, 1, 15, 14, 0, tzinfo=UTC)


def test_cron_trigger_fires_at_1300_utc_during_tournament():
    trigger = CronTrigger(hour=6, minute=0, timezone=ZoneInfo("America/Los_Angeles"))
    now = datetime(2026, 6, 14, 23, 0, tzinfo=UTC)
    nxt = trigger.get_next_fire_time(None, now)
    assert nxt.astimezone(UTC) == datetime(2026, 6, 15, 13, 0, tzinfo=UTC)


def test_kickoff_renders_pt_and_et():
    # 19:00 UTC on a June day = noon PDT / 3pm EDT
    ko = datetime(2026, 6, 12, 19, 0, tzinfo=UTC)
    assert fmt_kickoff(ko) == "12:00 PM PT / 3:00 PM ET"
