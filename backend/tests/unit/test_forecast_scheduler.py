# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""The scheduler respects weekdays and the minimum interval between attempts."""

from datetime import UTC, datetime, timedelta

import pytest

from app.modules.forecasting.scheduler import due


def test_default_weekly_schedule_and_selected_day() -> None:
    monday = datetime(2026, 12, 7, tzinfo=UTC)
    assert due("weekly", 0, monday, None)
    assert not due("weekly", 0, monday + timedelta(days=1), None)
    assert due("weekly", 1, monday + timedelta(days=1), None)


def test_daily_schedule_cannot_run_more_than_once_per_24_hours() -> None:
    monday = datetime(2026, 12, 7, tzinfo=UTC)
    assert not due("daily", 0, monday + timedelta(hours=23, minutes=59), monday)
    assert due("daily", 0, monday + timedelta(days=1), monday)


def test_reject_invalid_schedule_or_naive_time() -> None:
    now = datetime(2026, 12, 7, tzinfo=UTC)
    with pytest.raises(ValueError):
        due("hourly", 0, now, None)
    with pytest.raises(ValueError):
        due("weekly", 7, now, None)
    with pytest.raises(ValueError):
        due("daily", 0, now.replace(tzinfo=None), None)
