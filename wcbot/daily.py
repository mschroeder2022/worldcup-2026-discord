"""The two scheduled daily posts (America/Los_Angeles):

- morning schedule  (the day's matchups, kickoff times, venues, US TV)
- evening results    (final scores for the day's matches)

Both are idempotent via SQLite state and have a catch-up path that recovers a
post missed during downtime.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, time as dtime

from .config import Config
from .embeds import daily_results_embed, daily_schedule_embed, rest_day_embed
from .providers.base import DataProvider, ProviderError
from .state import RESULTS, SCHEDULE, StateStore
from .timeutils import PACIFIC, now_utc
from .webhook import DiscordPoster

log = logging.getLogger(__name__)


def daily_key(day: date) -> str:
    return f"daily:{day.isoformat()}"


def results_key(day: date) -> str:
    return f"results:{day.isoformat()}"


class DailyPoster:
    def __init__(
        self,
        cfg: Config,
        provider: DataProvider,
        poster: DiscordPoster,
        state: StateStore,
        team_groups_fn=None,
        overrides: dict[str, str] | None = None,
    ):
        self.cfg = cfg
        self.provider = provider
        self.poster = poster
        self.state = state
        self.team_groups_fn = team_groups_fn or (lambda: {})
        self.overrides = overrides or {}

    # ----------------------------------------------- morning schedule post --

    def post_for_day(self, day: date, force: bool = False) -> bool:
        """Post the schedule for `day` (a PT date). Idempotent unless force."""
        key = daily_key(day)
        if not force and self.state.has_posted(key, SCHEDULE):
            log.debug("Daily schedule for %s already posted", day)
            return False

        matches = self.provider.get_matches_for_local_date(day, PACIFIC)

        if not matches and not self.cfg.post_rest_day:
            self.state.mark(key, SCHEDULE)
            log.info("Rest day %s — POST_REST_DAY off, skipping", day)
            return False

        if matches:
            embed = daily_schedule_embed(
                matches, day, team_groups=self._team_groups(), overrides=self.overrides
            )
        else:
            embed = rest_day_embed(day)

        if not force and not self.state.claim(key, SCHEDULE):
            return False  # another job won the race
        ok = self.poster.post(embeds=[embed])
        if ok:
            # Record even forced (CLI) posts so the service won't repeat them.
            self.state.mark(key, SCHEDULE)
        elif not force:
            self.state.release(key, SCHEDULE)
        return ok

    def cron_job(self) -> None:
        """Fired by APScheduler at the configured morning PT time."""
        try:
            self.post_for_day(now_utc().astimezone(PACIFIC).date())
        except ProviderError as exc:
            log.error("Daily schedule fetch failed, will retry via catch-up: %s", exc)
        except Exception:
            log.exception("Daily schedule post failed")

    def catch_up(self) -> None:
        """Recovery: if the morning post time has passed and nothing was sent
        (missed cron, restart, transient API failure), send it now."""
        self._catch_up(
            SCHEDULE, daily_key, self.cron_job,
            self.cfg.daily_post_hour, self.cfg.daily_post_minute,
        )

    # ------------------------------------------------ evening results post --

    def post_results_for_day(self, day: date, force: bool = False) -> bool:
        """Post final scores for `day` (a PT date). Idempotent unless force."""
        key = results_key(day)
        if not force and self.state.has_posted(key, RESULTS):
            log.debug("Daily results for %s already posted", day)
            return False

        matches = self.provider.get_matches_for_local_date(day, PACIFIC)
        if not matches:
            # No games to report — mark handled so catch-up stops retrying.
            self.state.mark(key, RESULTS)
            log.info("No matches on %s — no results to post", day)
            return False

        embed = daily_results_embed(matches, day)
        if not force and not self.state.claim(key, RESULTS):
            return False  # another job won the race
        ok = self.poster.post(embeds=[embed])
        if ok:
            self.state.mark(key, RESULTS)
        elif not force:
            self.state.release(key, RESULTS)
        return ok

    def results_cron_job(self) -> None:
        """Fired by APScheduler at the configured evening PT time."""
        try:
            self.post_results_for_day(now_utc().astimezone(PACIFIC).date())
        except ProviderError as exc:
            log.error("Daily results fetch failed, will retry via catch-up: %s", exc)
        except Exception:
            log.exception("Daily results post failed")

    def results_catch_up(self) -> None:
        """Recovery for a missed evening results post."""
        self._catch_up(
            RESULTS, results_key, self.results_cron_job,
            self.cfg.results_post_hour, self.cfg.results_post_minute,
        )

    # --------------------------------------------------------------- shared --

    def _catch_up(self, post_type, key_fn, cron_job, hour, minute) -> None:
        now_pt = now_utc().astimezone(PACIFIC)
        if now_pt.time() < dtime(hour, minute):
            return
        key = key_fn(now_pt.date())
        if self.state.has_posted(key, post_type):
            return
        log.info("%s for %s not yet posted — catching up", post_type, now_pt.date())
        cron_job()

    def _team_groups(self) -> dict[str, str]:
        try:
            return self.team_groups_fn()
        except ProviderError as exc:
            log.warning("Standings unavailable for group labels: %s", exc)
            return {}
