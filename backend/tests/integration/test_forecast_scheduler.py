# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Scheduled attempts honor each restaurant's settings and persist their claim."""

from datetime import UTC, date, datetime, timedelta
from unittest.mock import Mock
from uuid import UUID

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.modules.forecasting import scheduler
from app.modules.forecasting.service import ForecastRunResult, run_forecast
from tests.integration.helpers import add_import_coverage, add_restaurant
from tests.integration.test_forecast_runs import FIRST_DAY, LAST_DAY, add_history


def test_runs_only_due_restaurants_once_per_day(
    migrated_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    factory = sessionmaker(bind=migrated_engine)
    monday = datetime(2026, 12, 7, tzinfo=UTC)
    with factory() as db:
        weekly = add_restaurant(db, "Weekly")
        daily = add_restaurant(db, "Daily")
        archived = add_restaurant(db, "Archived")
        for restaurant_id in (weekly, daily, archived):
            add_import_coverage(db, restaurant_id, date(2026, 1, 1), monday.date())
        db.execute(
            text("INSERT INTO forecast_schedules (restaurant_id, frequency) VALUES (:id, 'daily')"),
            {"id": daily},
        )
        db.execute(
            text("UPDATE restaurants SET archived_at = :now WHERE id = :id"),
            {"now": monday, "id": archived},
        )
        db.commit()

    run = Mock()
    monkeypatch.setattr(scheduler, "run_forecast", run)
    scheduler.run_due(factory, monday)
    scheduler.run_due(factory, monday + timedelta(hours=12))
    scheduler.run_due(factory, monday + timedelta(days=1))

    calls = run.call_args_list
    assert [call.kwargs["restaurant_id"] for call in calls].count(weekly) == 1
    assert [call.kwargs["restaurant_id"] for call in calls].count(daily) == 2
    assert all(call.kwargs["restaurant_id"] != archived for call in calls)
    assert calls[0].kwargs["training_start"] == date(2026, 1, 1)
    assert calls[0].kwargs["training_end"] == date(2026, 12, 7)


def test_unexpected_restaurant_error_does_not_stop_other_restaurants(
    migrated_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    factory = sessionmaker(bind=migrated_engine)
    with factory() as db:
        failing = add_restaurant(db, "Failing")
        succeeding = add_restaurant(db, "Succeeding")
        add_import_coverage(db, failing, date(2026, 1, 1), date(2026, 12, 7))
        add_import_coverage(db, succeeding, date(2026, 1, 1), date(2026, 12, 7))
        db.commit()

    calls: list[UUID] = []

    def flaky_run(
        db: Session, *, restaurant_id: UUID, provider: str, training_start: date, training_end: date
    ) -> None:
        calls.append(restaurant_id)
        if restaurant_id == failing:
            raise RuntimeError("unexpected forecast failure")

    monkeypatch.setattr(scheduler, "run_forecast", flaky_run)
    scheduler.run_due(factory, datetime(2026, 12, 7, tzinfo=UTC))

    assert failing in calls
    assert succeeding in calls


def test_scheduled_attempt_trains_and_saves_forecasts(
    migrated_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    factory = sessionmaker(bind=migrated_engine)
    with factory() as db:
        restaurant_id = add_restaurant(db)
        add_history(db, restaurant_id)
        db.execute(
            text("""
                INSERT INTO forecast_schedules (restaurant_id, start_day)
                VALUES (:id, :weekday)
            """),
            {"id": restaurant_id, "weekday": (LAST_DAY + timedelta(days=1)).weekday()},
        )
        db.commit()

    def fast_run(
        db: Session, *, restaurant_id: UUID, provider: str, training_start: date, training_end: date
    ) -> ForecastRunResult:
        return run_forecast(
            db,
            restaurant_id=restaurant_id,
            provider=provider,
            training_start=training_start,
            training_end=training_end,
            num_boost_round=2,
            backtest_origins=2,
        )

    monkeypatch.setattr(scheduler, "run_forecast", fast_run)
    scheduler.run_due(
        factory, datetime.combine(LAST_DAY + timedelta(days=1), datetime.min.time(), UTC)
    )
    with factory() as db:
        run = db.execute(
            text("SELECT status, training_start, training_end FROM forecast_runs")
        ).one()
        assert (run.status, run.training_start, run.training_end) == ("done", FIRST_DAY, LAST_DAY)
        assert db.execute(text("SELECT count(*) FROM dish_forecasts")).scalar_one() == 28
