# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""A forecast run on imported fixture sales saves its run record and its forecasts."""

from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.modules.forecasting.model import FORECAST_HORIZON_DAYS, MODEL_VERSION
from app.modules.forecasting.service import ForecastRunResult, run_forecast
from tests.integration.helpers import (
    TOAST,
    add_import_coverage,
    add_item,
    add_restaurant,
    add_sale,
)

FIRST_DAY = date(2026, 7, 1)
DAYS = 100
LAST_DAY = FIRST_DAY + timedelta(days=DAYS - 1)


@pytest.fixture
def db(migrated_engine: Engine) -> Iterator[Session]:
    with Session(migrated_engine) as session:
        yield session


def add_history(db: Session, restaurant_id: UUID, *, days: int = DAYS) -> None:
    """A weekly-patterned dish with full history and a dish added 30 days before the end."""
    last_day = FIRST_DAY + timedelta(days=days - 1)
    add_import_coverage(db, restaurant_id, FIRST_DAY, last_day)
    add_item(db, restaurant_id, "gyro", price=Decimal("9.95"))
    add_item(db, restaurant_id, "new-dish", price=Decimal("6.95"))
    for offset in range(days):
        day = FIRST_DAY + timedelta(days=offset)
        add_sale(db, restaurant_id, "gyro", day, Decimal(offset % 7 + 2))
        if offset >= days - 30:
            add_sale(db, restaurant_id, "new-dish", day, Decimal("3"))


def forecast(
    db: Session, restaurant_id: UUID, *, training_end: date = LAST_DAY
) -> ForecastRunResult:
    return run_forecast(
        db,
        restaurant_id=restaurant_id,
        provider=TOAST,
        training_start=FIRST_DAY,
        training_end=training_end,
        num_boost_round=2,
        backtest_origins=2,
    )


def test_a_run_saves_its_settings_metrics_and_forecasts(db: Session) -> None:
    restaurant_id = add_restaurant(db)
    other_restaurant_id = add_restaurant(db, "Other Grill")
    add_history(db, restaurant_id)
    add_item(db, other_restaurant_id, "gyro")
    add_sale(db, other_restaurant_id, "gyro", LAST_DAY, Decimal("500"))
    db.commit()

    result = forecast(db, restaurant_id)

    run = db.execute(text("SELECT * FROM forecast_runs")).mappings().one()
    assert run["id"] == result.run_id
    assert run["restaurant_id"] == restaurant_id
    assert run["status"] == "done"
    assert run["model_version"] == MODEL_VERSION
    assert run["hyperparameters"]["num_boost_round"] == 2
    assert run["hyperparameters"]["eta"] == 0.05
    assert (run["training_start"], run["training_end"]) == (FIRST_DAY, LAST_DAY)
    assert run["metrics"]["backtest"]["origins"] == 2
    assert isinstance(run["metrics"]["model"]["wape"], str)
    assert isinstance(run["metrics"]["seasonal_naive"]["wape"], str)
    assert run["metrics"]["training"] == {
        "items": 2,
        "low_confidence_items": 1,
        "forecast_rows": 2 * FORECAST_HORIZON_DAYS,
        "holiday_effects": {},  # no event in the forecast days has an earlier year
    }
    assert run["finished_at"] is not None
    assert run["error"] is None

    forecasts = db.execute(
        text(
            "SELECT restaurant_id, pos_item_id, business_date, p10, p50, p90, low_confidence "
            "FROM dish_forecasts ORDER BY pos_item_id, business_date"
        )
    ).all()
    assert len(forecasts) == len(result.forecasts) == 2 * FORECAST_HORIZON_DAYS
    assert {row.restaurant_id for row in forecasts} == {restaurant_id}
    expected_days = [LAST_DAY + timedelta(days=offset) for offset in range(1, 15)]
    for item_id, low_confidence in (("gyro", False), ("new-dish", True)):
        item_rows = [row for row in forecasts if row.pos_item_id == item_id]
        assert [row.business_date for row in item_rows] == expected_days
        assert all(row.low_confidence is low_confidence for row in item_rows)
        assert all(Decimal(0) <= row.p10 <= row.p50 <= row.p90 for row in item_rows)


def test_a_failed_run_is_saved_as_failed_without_forecasts(db: Session) -> None:
    restaurant_id = add_restaurant(db)
    add_history(db, restaurant_id, days=40)  # too short for a 2-origin backtest
    db.commit()

    with pytest.raises(ValueError, match="needs at least"):
        forecast(db, restaurant_id, training_end=FIRST_DAY + timedelta(days=39))

    run = db.execute(text("SELECT status, error, finished_at FROM forecast_runs")).one()
    assert run.status == "failed"
    assert "needs at least" in run.error
    assert run.finished_at is not None
    assert db.execute(text("SELECT count(*) FROM dish_forecasts")).scalar_one() == 0


def test_a_training_end_after_the_imported_sales_fails_the_run(db: Session) -> None:
    restaurant_id = add_restaurant(db)
    add_history(db, restaurant_id)
    db.commit()

    with pytest.raises(ValueError, match="Imported sales end on"):
        forecast(db, restaurant_id, training_end=LAST_DAY + timedelta(days=3))

    assert db.execute(text("SELECT status FROM forecast_runs")).scalar_one() == "failed"


def test_an_invalid_training_window_saves_no_run(db: Session) -> None:
    restaurant_id = add_restaurant(db)
    db.commit()

    with pytest.raises(ValueError, match="training start"):
        forecast(db, restaurant_id, training_end=FIRST_DAY - timedelta(days=1))

    assert db.execute(text("SELECT count(*) FROM forecast_runs")).scalar_one() == 0
