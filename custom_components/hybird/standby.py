"""Standby power: what keeps drawing when nothing is in use.

It is the lowest 15-minute average power of the last 24 hours. Power fed in, such as by
a solar inverter on its own breaker, counts as zero.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, timedelta

from .const import STANDBY_MIN_INTERVALS

INTERVAL = timedelta(minutes=15)
WINDOW = timedelta(hours=24)


class StandbyTracker:
    """Keeps a day of 15-minute averages for the breakers on one controller."""

    def __init__(self) -> None:
        """Initialize without any history."""
        self._intervals: dict[datetime, dict[int, float]] = {}
        self._read_on: date | None = None

    def days_to_read(self, now: datetime) -> list[date]:
        """Return the UTC days to fetch: today, and yesterday on the day's first read.

        Yesterday's last interval was still open when it was last read, if ever.
        """
        today = now.date()
        if self._read_on == today:
            return [today]
        return [today - timedelta(days=1), today]

    def add(self, rows: Iterable[tuple[datetime, int, float]], now: datetime) -> None:
        """Store (interval start, breaker id, average power) rows and drop old ones."""
        for start, breaker_id, power in rows:
            self._intervals.setdefault(start, {})[breaker_id] = max(power, 0.0)
        self._intervals = {
            start: powers
            for start, powers in self._intervals.items()
            if start >= now - WINDOW
        }
        self._read_on = now.date()

    def _closed(self, now: datetime) -> list[dict[int, float]]:
        return [
            powers
            for start, powers in self._intervals.items()
            if start + INTERVAL <= now
        ]

    def breakers(self, now: datetime) -> dict[int, float]:
        """Return the standby power of each breaker with enough history."""
        history: dict[int, list[float]] = {}
        for powers in self._closed(now):
            for breaker_id, power in powers.items():
                history.setdefault(breaker_id, []).append(power)
        return {
            breaker_id: round(min(values), 1)
            for breaker_id, values in history.items()
            if len(values) >= STANDBY_MIN_INTERVALS
        }

    def total(self, now: datetime) -> float | None:
        """Return the lowest total of all breakers, or None without enough history.

        An interval that lacks a breaker seen in another one would understate it.
        """
        closed = self._closed(now)
        breaker_ids = {breaker_id for powers in closed for breaker_id in powers}
        totals = [
            sum(powers.values()) for powers in closed if powers.keys() == breaker_ids
        ]
        if len(totals) < STANDBY_MIN_INTERVALS:
            return None
        return round(min(totals), 1)
