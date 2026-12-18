"""Tests for standby power."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from custom_components.hybird.standby import INTERVAL, StandbyTracker

NOW = datetime(2026, 3, 19, 12, 5, tzinfo=UTC)


def _rows(
    powers: dict[int, float], count: int, until: datetime = NOW
) -> list[tuple[datetime, int, float]]:
    """Return a row per breaker for the last closed intervals before a time."""
    last = until.replace(minute=until.minute // 15 * 15, second=0) - INTERVAL
    return [
        (last - i * INTERVAL, breaker_id, power)
        for i in range(count)
        for breaker_id, power in powers.items()
    ]


def test_standby_is_the_lowest_closed_interval() -> None:
    """The running interval is ignored, however low its average is so far."""
    tracker = StandbyTracker()
    rows = _rows({1: 200.0, 2: 50.0}, 90)
    quiet = NOW - timedelta(hours=8)
    quiet = quiet.replace(minute=0)
    rows += [(quiet, 1, 30.0), (quiet, 2, 40.0)]
    rows += [(NOW.replace(minute=0), 1, 1.0), (NOW.replace(minute=0), 2, 1.0)]

    tracker.add(rows, NOW)

    assert tracker.breakers(NOW) == {1: 30.0, 2: 40.0}
    assert tracker.total(NOW) == 70.0


def test_standby_is_unknown_without_most_of_a_day() -> None:
    """A short history may miss the quiet hours, so it gives no number."""
    tracker = StandbyTracker()
    tracker.add(_rows({1: 200.0}, 40), NOW)

    assert tracker.breakers(NOW) == {}
    assert tracker.total(NOW) is None


def test_intervals_missing_a_breaker_do_not_lower_the_total() -> None:
    """A breaker that did not report is not the same as one that drew nothing."""
    tracker = StandbyTracker()
    rows = _rows({1: 200.0, 2: 50.0}, 90)
    tracker.add([row for row in rows if row[:2] != (rows[0][0], 1)], NOW)

    assert tracker.total(NOW) == 250.0


def test_power_fed_in_counts_as_zero() -> None:
    """A solar inverter's breaker does not hide what the rest draws."""
    tracker = StandbyTracker()
    tracker.add(_rows({1: -3000.0, 2: 50.0}, 90), NOW)

    assert tracker.total(NOW) == 50.0


def test_history_covers_the_last_day_only() -> None:
    """Quiet periods older than a day stop counting."""
    tracker = StandbyTracker()
    tracker.add(_rows({1: 10.0}, 90), NOW)
    later = NOW + timedelta(days=1)
    tracker.add(_rows({1: 100.0}, 96, later), later)

    assert tracker.breakers(later) == {1: 100.0}


def test_yesterday_is_read_once_a_day() -> None:
    """The first read of a UTC day also fetches the day before."""
    tracker = StandbyTracker()
    yesterday, today = date(2026, 3, 18), date(2026, 3, 19)

    assert tracker.days_to_read(NOW) == [yesterday, today]
    tracker.add([], NOW)
    assert tracker.days_to_read(NOW) == [today]
    assert tracker.days_to_read(NOW + timedelta(days=1)) == [
        today,
        today + timedelta(days=1),
    ]
