"""Discord embed builders. Pure functions: models in, embed dicts out."""

from __future__ import annotations

from datetime import date

from .flags import flag
from .models import Match
from .timeutils import fmt_kickoff

COLOR_SCHEDULE = 0xC9A227  # gold
COLOR_RESULTS = 0x2ECC71  # green


def matchup(match: Match) -> str:
    return (
        f"{flag(match.home.abbreviation)} {match.home.name} vs "
        f"{flag(match.away.abbreviation)} {match.away.name}"
    )


def broadcast_text(match: Match, overrides: dict[str, str] | None = None) -> str:
    if overrides and match.event_id in overrides:
        return overrides[match.event_id]
    return ", ".join(match.broadcasts) if match.broadcasts else "TBD"


def stage_text(match: Match, team_groups: dict[str, str] | None = None) -> str:
    """Prefer a concrete group label ('Group A') over the generic stage name."""
    for name in (match.home.name, match.away.name):
        group = (team_groups or {}).get(name)
        if group:
            return group
    return match.stage or "World Cup"


# --------------------------------------------------- morning schedule post --


def daily_schedule_embed(
    matches: list[Match],
    day: date,
    team_groups: dict[str, str] | None = None,
    overrides: dict[str, str] | None = None,
) -> dict:
    fields = []
    for match in matches[:25]:  # Discord caps embeds at 25 fields
        fields.append(
            {
                "name": matchup(match),
                "value": (
                    f"🕒 {fmt_kickoff(match.kickoff_utc)}\n"
                    f"🏟️ {match.venue or 'TBD'} — {match.city or 'TBD'}\n"
                    f"🎯 {stage_text(match, team_groups)} • "
                    f"📺 {broadcast_text(match, overrides)}"
                ),
                "inline": False,
            }
        )
    plural = "match" if len(matches) == 1 else "matches"
    return {
        "title": f"🏆 World Cup 2026 — {day.strftime('%A, %B ')}{day.day}",
        "description": f"{len(matches)} {plural} today. All times PT / ET.",
        "color": COLOR_SCHEDULE,
        "fields": fields,
    }


def rest_day_embed(day: date) -> dict:
    return {
        "title": f"🏆 World Cup 2026 — {day.strftime('%A, %B ')}{day.day}",
        "description": "No matches today — rest day. ⚽💤",
        "color": COLOR_SCHEDULE,
    }


# ---------------------------------------------------- evening results post --


def result_label(match: Match) -> str:
    """'FT' (decided in 90'), 'AET' (extra time), or 'Pens' (shootout)."""
    if (
        match.home.shootout_score is not None
        and match.away.shootout_score is not None
    ):
        return "Pens"
    text = f"{match.status.detail} {match.status.name}".lower()
    if "pen" in text:
        return "Pens"
    if "aet" in text or "extra time" in text:
        return "AET"
    return "FT"


def result_line(match: Match) -> str:
    """One match's outcome for the daily results roundup."""
    home_score = match.home.score if match.home.score is not None else 0
    away_score = match.away.score if match.away.score is not None else 0
    if match.status.state == "post":
        label = result_label(match)
        line = f"🏁 **{home_score}–{away_score}** · {label}"
        if label == "Pens":
            hs, as_ = match.home.shootout_score, match.away.shootout_score
            if hs is not None and as_ is not None:
                line = f"🏁 **{home_score}–{away_score}** · Pens {hs}–{as_}"
        return line
    if match.status.state == "in":
        detail = match.status.detail or "in progress"
        return f"🔴 LIVE **{home_score}–{away_score}** · {detail}"
    return f"🕒 {fmt_kickoff(match.kickoff_utc)} — not started"


def daily_results_embed(matches: list[Match], day: date) -> dict:
    fields = []
    for match in matches[:25]:  # Discord caps embeds at 25 fields
        fields.append(
            {
                "name": matchup(match),
                "value": result_line(match),
                "inline": False,
            }
        )
    plural = "result" if len(matches) == 1 else "results"
    return {
        "title": f"🏁 World Cup 2026 — {day.strftime('%A, %B ')}{day.day} Results",
        "description": f"{len(matches)} {plural} today.",
        "color": COLOR_RESULTS,
        "fields": fields,
    }
