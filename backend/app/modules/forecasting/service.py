# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Forecasting data preparation independent of HTTP handling."""

from collections.abc import Mapping
from datetime import date, timedelta
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.forecasting import repository
from app.modules.forecasting.backtest import (
    DEFAULT_ORIGINS,
    FEATURE_HISTORY_DAYS,
    BacktestResult,
    run_backtest,
)
from app.modules.forecasting.features import TrainingFeatureRow, build_training_features
from app.modules.forecasting.model import (
    DEFAULT_NUM_BOOST_ROUND,
    DailyQuantileForecast,
    DishQuantileModel,
    forecast_dishes,
    train_dish_models,
)


def get_training_data(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    start_date: date,
    end_date: date,
) -> list[repository.DailyDishSales]:
    """Load item/day quantities from imported sales for the inclusive date window."""
    if start_date > end_date:
        raise ValueError("The start date must be on or before the end date.")
    return repository.training_sales(
        db,
        restaurant_id=restaurant_id,
        provider=provider,
        start_date=start_date,
        end_date=end_date,
    )


def get_training_features(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    start_date: date,
    end_date: date,
) -> list[TrainingFeatureRow]:
    """Load leakage-safe model features for the inclusive target-date range."""
    if start_date > end_date:
        raise ValueError("The start date must be on or before the end date.")
    history_start = start_date - timedelta(days=28)
    history = repository.training_sales(
        db,
        restaurant_id=restaurant_id,
        provider=provider,
        start_date=history_start,
        end_date=end_date,
    )
    return [
        row
        for row in build_training_features(history)
        if start_date <= row.business_date <= end_date
    ]


def train_models(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    start_date: date,
    end_date: date,
    parameters: Mapping[str, int | float | str] | None = None,
    num_boost_round: int = DEFAULT_NUM_BOOST_ROUND,
) -> dict[str, DishQuantileModel]:
    """Train one packaged P10/P50/P90 XGBoost model for each dish in the date window."""
    rows = get_training_features(
        db,
        restaurant_id=restaurant_id,
        provider=provider,
        start_date=start_date,
        end_date=end_date,
    )
    return train_dish_models(rows, parameters=parameters, num_boost_round=num_boost_round)


def forecast_models(
    models: Mapping[str, DishQuantileModel],
    history: list[repository.DailyDishSales],
) -> list[DailyQuantileForecast]:
    """Return each model's 14-day P10/P50/P90 forecast from supplied imported history."""
    return forecast_dishes(models, history)


def backtest_models(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    start_date: date,
    end_date: date,
    training_days: int | None = None,
    origins: int = DEFAULT_ORIGINS,
    parameters: Mapping[str, int | float | str] | None = None,
    num_boost_round: int = DEFAULT_NUM_BOOST_ROUND,
) -> BacktestResult:
    """Run the rolling-origin backtest on imported sales from start_date to end_date.

    The last origin's 14-day horizon ends on the last imported day in the window.
    """
    if start_date > end_date:
        raise ValueError("The start date must be on or before the end date.")
    history = repository.training_sales(
        db,
        restaurant_id=restaurant_id,
        provider=provider,
        start_date=start_date - timedelta(days=FEATURE_HISTORY_DAYS),
        end_date=end_date,
    )
    return run_backtest(
        history,
        training_start=start_date,
        training_days=training_days,
        origins=origins,
        parameters=parameters,
        num_boost_round=num_boost_round,
    )
