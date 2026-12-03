# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Per-dish XGBoost quantile model training and forecasting."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.modules.forecasting.features import build_training_features
from app.modules.forecasting.model import (
    FORECAST_HORIZON_DAYS,
    forecast_dishes,
    train_dish_models,
)
from app.modules.forecasting.repository import DailyDishSales


def histories() -> list[DailyDishSales]:
    start = date(2026, 1, 1)
    return [
        DailyDishSales(
            item_id=item_id,
            item_name=f"Dish {item_id}",
            business_date=start + timedelta(days=index),
            quantity=Decimal(str((index % 7) + offset)),
            price=Decimal("10.00"),
        )
        for item_id, offset in (("first", 1), ("second", 3))
        for index in range(70)
    ]


def test_training_builds_a_quantile_bundle_per_dish() -> None:
    rows = build_training_features(histories())

    models = train_dish_models(rows, num_boost_round=3)

    assert set(models) == {"first", "second"}
    assert models["first"].item_name == "Dish first"
    assert models["first"].p10 is not models["first"].p50
    assert models["first"].p50 is not models["first"].p90


def test_forecast_returns_ordered_nonnegative_quantiles_for_14_days() -> None:
    sales = histories()
    models = train_dish_models(build_training_features(sales), num_boost_round=3)

    forecasts = forecast_dishes(models, sales)

    assert len(forecasts) == len(models) * FORECAST_HORIZON_DAYS
    first_item = [row for row in forecasts if row.item_id == "first"]
    assert first_item[0].business_date == sales[69].business_date + timedelta(days=1)
    assert first_item[-1].business_date == sales[69].business_date + timedelta(days=14)
    assert all(Decimal(0) <= row.p10 <= row.p50 <= row.p90 for row in forecasts)


def test_training_rejects_empty_data_and_invalid_boost_rounds() -> None:
    with pytest.raises(ValueError, match="training row"):
        train_dish_models([])
    with pytest.raises(ValueError, match="num_boost_round"):
        train_dish_models(build_training_features(histories()), num_boost_round=0)


def test_forecasting_requires_history_for_every_trained_dish() -> None:
    sales = histories()
    models = train_dish_models(build_training_features(sales), num_boost_round=2)

    with pytest.raises(ValueError, match="No sales history"):
        forecast_dishes(models, sales[:70])
