"""Configuration loaded from environment / .env."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    webhook_url: str
    daily_post_hour: int = 6
    daily_post_minute: int = 0
    results_post_hour: int = 22
    results_post_minute: int = 0
    post_rest_day: bool = True
    state_db_path: str = "state.db"
    broadcasts_override_path: str = "broadcasts_override.json"
    league: str = "fifa.world"
    dry_run: bool = False


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _hhmm(name: str, default: tuple[int, int]) -> tuple[int, int]:
    raw = os.environ.get(name, "").strip()
    try:
        hour_s, minute_s = raw.split(":")
        return int(hour_s), int(minute_s)
    except ValueError:
        return default


def load_config(dry_run: bool = False) -> Config:
    load_dotenv()
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not webhook_url and not dry_run:
        raise SystemExit(
            "DISCORD_WEBHOOK_URL is not set. Put it in .env (see .env.example), "
            "or run with --dry-run to print embeds without posting."
        )
    daily_hour, daily_minute = _hhmm("DAILY_POST_TIME", (6, 0))
    results_hour, results_minute = _hhmm("RESULTS_POST_TIME", (22, 0))
    return Config(
        webhook_url=webhook_url,
        daily_post_hour=daily_hour,
        daily_post_minute=daily_minute,
        results_post_hour=results_hour,
        results_post_minute=results_minute,
        post_rest_day=_bool("POST_REST_DAY", True),
        state_db_path=os.environ.get("STATE_DB_PATH", "state.db").strip() or "state.db",
        broadcasts_override_path=os.environ.get(
            "BROADCASTS_OVERRIDE_PATH", "broadcasts_override.json"
        ).strip(),
        league=os.environ.get("LEAGUE_SLUG", "fifa.world").strip() or "fifa.world",
        dry_run=dry_run,
    )
