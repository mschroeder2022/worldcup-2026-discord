"""Wiring: config + provider + poster + state + APScheduler jobs."""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from .config import Config
from .daily import DailyPoster
from .providers import DataProvider, EspnProvider
from .state import StateStore
from .timeutils import PACIFIC
from .webhook import DiscordPoster

log = logging.getLogger(__name__)

_TEAM_GROUPS_TTL = 3600.0


def load_broadcast_overrides(path: str) -> dict[str, str]:
    """Optional broadcasts_override.json: {"<event_id>": "Network"}."""
    p = Path(path)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text())
        return {str(k): str(v) for k, v in data.items()}
    except (ValueError, OSError) as exc:
        log.warning("Could not read %s: %s", path, exc)
        return {}


class TeamGroupsCache:
    """team display name -> 'Group X', derived from standings, cached 1h."""

    def __init__(self, provider: DataProvider):
        self.provider = provider
        self._value: dict[str, str] = {}
        self._at: float = 0.0

    def __call__(self) -> dict[str, str]:
        now = time.monotonic()
        if self._value and now - self._at < _TEAM_GROUPS_TTL:
            return self._value
        mapping: dict[str, str] = {}
        for group in self.provider.get_standings():
            for row in group.rows:
                mapping[row.team] = group.name
        if mapping:
            self._value, self._at = mapping, now
        return mapping


def build(cfg: Config) -> tuple[DailyPoster, StateStore]:
    provider = EspnProvider(league=cfg.league)
    poster = DiscordPoster(cfg.webhook_url, dry_run=cfg.dry_run)
    # Dry runs use an in-memory state DB so experiments never block real posts.
    state = StateStore(":memory:" if cfg.dry_run else cfg.state_db_path)
    team_groups = TeamGroupsCache(provider)
    overrides = load_broadcast_overrides(cfg.broadcasts_override_path)
    daily = DailyPoster(cfg, provider, poster, state, team_groups, overrides)
    return daily, state


def run_service(cfg: Config) -> None:
    daily, _ = build(cfg)

    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(
        daily.cron_job,
        CronTrigger(
            hour=cfg.daily_post_hour, minute=cfg.daily_post_minute, timezone=PACIFIC
        ),
        id="daily-schedule",
        misfire_grace_time=3600,
    )
    scheduler.add_job(
        daily.results_cron_job,
        CronTrigger(
            hour=cfg.results_post_hour, minute=cfg.results_post_minute, timezone=PACIFIC
        ),
        id="daily-results",
        misfire_grace_time=3600,
    )
    scheduler.add_job(
        daily.catch_up,
        "interval",
        minutes=10,
        id="schedule-catchup",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        daily.results_catch_up,
        "interval",
        minutes=10,
        id="results-catchup",
        max_instances=1,
        coalesce=True,
    )

    log.info(
        "Service starting (dry_run=%s, schedule %02d:%02d PT, results %02d:%02d PT)",
        cfg.dry_run,
        cfg.daily_post_hour,
        cfg.daily_post_minute,
        cfg.results_post_hour,
        cfg.results_post_minute,
    )
    # Missed-post recovery on startup.
    daily.catch_up()
    daily.results_catch_up()
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        log.info("Shutting down")
