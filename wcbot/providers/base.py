"""Abstract data source. Swap implementations without touching formatting."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from zoneinfo import ZoneInfo

    from ..models import GroupTable, Match, MatchSummary


class ProviderError(Exception):
    """Raised when the upstream API is unreachable / unusable right now."""


class DataProvider(ABC):
    @abstractmethod
    def get_matches(self, day: date) -> "list[Match]":
        """All matches the source files under the given calendar day."""

    @abstractmethod
    def get_summary(self, event_id: str) -> "MatchSummary":
        """Goals / cards / team stats for one match."""

    @abstractmethod
    def get_standings(self) -> "list[GroupTable]":
        """Current group tables (empty list once the source stops providing them)."""

    def get_matches_for_local_date(self, day: date, tz: "ZoneInfo") -> "list[Match]":
        """Matches whose kickoff falls on `day` in `tz`.

        The upstream may bucket by a different timezone, so fetch the
        adjacent day too, merge by event id, then filter on actual kickoff.
        """
        merged: dict[str, "Match"] = {}
        for d in (day, day + timedelta(days=1)):
            for m in self.get_matches(d):
                merged[m.event_id] = m
        out = [
            m for m in merged.values() if m.kickoff_utc.astimezone(tz).date() == day
        ]
        out.sort(key=lambda m: m.kickoff_utc)
        return out
