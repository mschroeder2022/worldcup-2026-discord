"""CLI entry point.

    python -m wcbot run                      # the long-running service
    python -m wcbot post-schedule --dry-run  # print today's schedule embed
    python -m wcbot post-schedule --date 20260613
    python -m wcbot post-results --dry-run   # print today's results embed
"""

from __future__ import annotations

import argparse
import logging
from datetime import date, datetime

from .app import build, run_service
from .config import load_config
from .timeutils import PACIFIC, now_utc


def _parse_yyyymmdd(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y%m%d").date()
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected YYYYMMDD") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="wcbot", description="World Cup 2026 Discord webhook notifier"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print embeds to the console instead of posting to Discord",
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("run", help="run the scheduler service (default)")
    p_sched = sub.add_parser("post-schedule", help="post one day's schedule and exit")
    p_sched.add_argument(
        "--date",
        type=_parse_yyyymmdd,
        default=None,
        help="PT calendar day as YYYYMMDD (default: today in PT)",
    )
    p_results = sub.add_parser("post-results", help="post one day's results and exit")
    p_results.add_argument(
        "--date",
        type=_parse_yyyymmdd,
        default=None,
        help="PT calendar day as YYYYMMDD (default: today in PT)",
    )

    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    cfg = load_config(dry_run=args.dry_run)
    command = args.command or "run"

    if command == "run":
        run_service(cfg)
        return 0

    daily, _ = build(cfg)
    if command == "post-schedule":
        day = args.date or now_utc().astimezone(PACIFIC).date()
        daily.post_for_day(day, force=True)
    elif command == "post-results":
        day = args.date or now_utc().astimezone(PACIFIC).date()
        daily.post_results_for_day(day, force=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
