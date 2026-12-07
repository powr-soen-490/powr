# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Per-dish XGBoost quantile model training and forecasting."""

from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal
from typing import cast

import numpy as np
import numpy.typing as npt
import pytest
import xgboost as xgb

from app.modules.forecasting.features import build_training_features
from app.modules.forecasting.model import (
    FORECAST_HORIZON_DAYS,
    MIN_XGBOOST_HISTORY_DAYS,
    DishQuantileModel,
    forecast_dishes,
    train_and_forecast,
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


def test_under_eight_weeks_uses_weekday_average_fallback() -> None:
    sales = histories()[: MIN_XGBOOST_HISTORY_DAYS - 1]
    models = train_dish_models(build_training_features(sales), num_boost_round=2)

    assert models["first"].low_confidence is True
    assert models["first"].p10 is None
    assert models["first"].p50 is None
    assert models["first"].p90 is None

    forecasts = forecast_dishes(models, sales)
    item_forecasts = [row for row in forecasts if row.item_id == "first"]

    assert len(item_forecasts) == FORECAST_HORIZON_DAYS
    assert all(row.low_confidence for row in item_forecasts)
    assert all(row.p10 == row.p50 == row.p90 for row in item_forecasts)
    for forecast in item_forecasts:
        weekday_values = [
            row.quantity
            for row in sales[-28:]
            if row.business_date.weekday() == forecast.business_date.weekday()
        ]
        assert forecast.p50 == sum(weekday_values, Decimal(0)) / len(weekday_values)


def test_exactly_eight_weeks_uses_xgboost() -> None:
    sales = histories()[:MIN_XGBOOST_HISTORY_DAYS]

    models = train_dish_models(build_training_features(sales), num_boost_round=2)

    assert models["first"].low_confidence is False
    assert models["first"].p10 is not None
    assert models["first"].p50 is not None
    assert models["first"].p90 is not None


def test_fallback_uses_all_recent_days_when_weekday_is_unobserved() -> None:
    sales = histories()[:3]
    models = train_dish_models(build_training_features(sales), num_boost_round=2)

    forecasts = forecast_dishes(models, sales)
    first_forecast = next(row for row in forecasts if row.item_id == "first")

    assert first_forecast.low_confidence
    assert first_forecast.p50 == Decimal("2")


def test_forecast_returns_ordered_nonnegative_quantiles_for_14_days() -> None:
    sales = histories()
    models = train_dish_models(build_training_features(sales), num_boost_round=3)

    forecasts = forecast_dishes(models, sales)

    assert len(forecasts) == len(models) * FORECAST_HORIZON_DAYS
    first_item = [row for row in forecasts if row.item_id == "first"]
    assert first_item[0].business_date == sales[69].business_date + timedelta(days=1)
    assert first_item[-1].business_date == sales[69].business_date + timedelta(days=14)
    assert all(not row.low_confidence for row in forecasts)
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


class StubBooster:
    """Predicts from the named feature values, so a test controls the model's output."""

    def __init__(
        self, feature_names: tuple[str, ...], predict: Callable[[dict[str, float]], float]
    ) -> None:
        self.feature_names = feature_names
        self.predict = predict

    def inplace_predict(self, data: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
        values = dict(zip(self.feature_names, (float(value) for value in data[0]), strict=True))
        return np.array([self.predict(values)])


def stub_model(
    p10: Callable[[dict[str, float]], float],
    p50: Callable[[dict[str, float]], float],
    p90: Callable[[dict[str, float]], float],
) -> DishQuantileModel:
    names = tuple(build_training_features(histories())[0].features)
    return DishQuantileModel(
        item_id="first",
        item_name="Dish first",
        feature_names=names,
        p10=cast(xgb.Booster, StubBooster(names, p10)),
        p50=cast(xgb.Booster, StubBooster(names, p50)),
        p90=cast(xgb.Booster, StubBooster(names, p90)),
        low_confidence=False,
    )


def test_negative_predictions_become_zero_and_crossed_quantiles_are_sorted() -> None:
    model = stub_model(lambda _: 5.0, lambda _: -2.0, lambda _: 1.0)

    forecasts = forecast_dishes({"first": model}, histories())

    assert len(forecasts) == FORECAST_HORIZON_DAYS
    assert all(
        (row.p10, row.p50, row.p90) == (Decimal(0), Decimal(1), Decimal(5)) for row in forecasts
    )


def test_each_days_p50_is_fed_back_as_the_next_days_history() -> None:
    def next_day(values: dict[str, float]) -> float:
        return values["lag_1"] + 1

    model = stub_model(next_day, next_day, next_day)
    sales = [row for row in histories() if row.item_id == "first"]

    forecasts = forecast_dishes({"first": model}, sales)

    last_quantity = sales[-1].quantity
    assert [row.p50 for row in forecasts] == [
        last_quantity + day for day in range(1, FORECAST_HORIZON_DAYS + 1)
    ]


def test_every_dish_gets_14_consecutive_days_after_its_own_last_sale() -> None:
    sales = histories()
    models = train_dish_models(build_training_features(sales), num_boost_round=2)
    second_ends_early = [
        row for row in sales if row.item_id == "first" or row.business_date <= date(2026, 3, 5)
    ]

    forecasts = forecast_dishes(models, second_ends_early)

    for item_id in ("first", "second"):
        last_sale = max(row.business_date for row in second_ends_early if row.item_id == item_id)
        days = [row.business_date for row in forecasts if row.item_id == item_id]
        assert days == [last_sale + timedelta(days=offset) for offset in range(1, 15)]


def test_a_coverage_gap_before_start_does_not_shift_the_forecast_days() -> None:
    """History ends June 12 but the forecast starts June 15: forecast June 15-28, not 13-26."""
    model = stub_model(lambda _: 1.0, lambda _: 2.0, lambda _: 3.0)
    start = date(2026, 3, 15)
    sales = [
        row
        for row in histories()
        if row.item_id == "first" and row.business_date <= start - timedelta(days=3)
    ]

    forecasts = forecast_dishes({"first": model}, sales, start=start)

    assert [row.business_date for row in forecasts] == [
        start + timedelta(days=offset) for offset in range(FORECAST_HORIZON_DAYS)
    ]


def test_gap_days_stay_missing_instead_of_being_predicted() -> None:
    seen_lag_1: list[float] = []

    def record(values: dict[str, float]) -> float:
        seen_lag_1.append(values["lag_1"])
        return 4.0

    model = stub_model(lambda _: 4.0, record, lambda _: 4.0)
    start = date(2026, 3, 15)
    sales = [
        row
        for row in histories()
        if row.item_id == "first" and row.business_date <= start - timedelta(days=3)
    ]

    forecast_dishes({"first": model}, sales, start=start)

    assert np.isnan(seen_lag_1[0])  # the day before start has no sales and no prediction
    assert seen_lag_1[1:] == [4.0] * (FORECAST_HORIZON_DAYS - 1)


def test_fallback_after_a_gap_starts_at_start_and_averages_the_28_days_before_it() -> None:
    sales = [row for row in histories() if row.item_id == "first"][:20]
    models = train_dish_models(build_training_features(sales), num_boost_round=2)
    start = sales[-1].business_date + timedelta(days=4)

    forecasts = forecast_dishes(models, sales, start=start)

    assert forecasts[0].business_date == start
    assert len(forecasts) == FORECAST_HORIZON_DAYS
    window = [row for row in sales if row.business_date >= start - timedelta(days=28)]
    for forecast in forecasts:
        weekday_values = [
            row.quantity
            for row in window
            if row.business_date.weekday() == forecast.business_date.weekday()
        ] or [row.quantity for row in window]
        assert forecast.p50 == sum(weekday_values, Decimal(0)) / len(weekday_values)


def test_history_on_or_after_start_is_rejected() -> None:
    model = stub_model(lambda _: 1.0, lambda _: 1.0, lambda _: 1.0)
    sales = [row for row in histories() if row.item_id == "first"]

    with pytest.raises(ValueError, match="reaches the first forecast day"):
        forecast_dishes({"first": model}, sales, start=sales[-1].business_date)


def test_train_and_forecast_starts_every_dish_at_the_origin_despite_a_gap() -> None:
    sales = histories()
    origin = sales[69].business_date + timedelta(days=1)
    second_has_gap = [
        row
        for row in sales
        if row.item_id == "first" or row.business_date <= origin - timedelta(days=3)
    ]

    trained = train_and_forecast(
        second_has_gap,
        build_training_features(second_has_gap),
        training_start=sales[0].business_date,
        origin=origin,
        num_boost_round=2,
    )

    for item_id in ("first", "second"):
        days = [row.business_date for row in trained.forecasts if row.item_id == item_id]
        assert days == [origin + timedelta(days=offset) for offset in range(14)]


def test_fallback_and_xgboost_dishes_are_flagged_separately_in_one_forecast() -> None:
    sales = [
        row
        for row in histories()
        if row.item_id == "first" or row.business_date >= date(2026, 2, 10)
    ]
    models = train_dish_models(build_training_features(sales), num_boost_round=2)

    forecasts = forecast_dishes(models, sales)

    flags = {(row.item_id, row.low_confidence) for row in forecasts}
    assert flags == {("first", False), ("second", True)}
    assert all(Decimal(0) <= row.p10 <= row.p50 <= row.p90 for row in forecasts)


def test_holiday_forecasts_are_scaled_by_effects_learned_before_the_training_window() -> None:
    """Thanksgiving 2024 sold 4 of a usual 10. Training starts after it, so only the holiday
    effect, learned from all earlier history, can lower Thanksgiving 2025."""
    first, origin = date(2024, 10, 1), date(2025, 11, 24)
    thanksgiving_2024, thanksgiving_2025 = date(2024, 11, 28), date(2025, 11, 27)
    sales = [
        DailyDishSales(
            item_id="gyro",
            item_name="Gyro",
            business_date=first + timedelta(days=offset),
            quantity=Decimal(4 if first + timedelta(days=offset) == thanksgiving_2024 else 10),
            price=Decimal("9.95"),
        )
        for offset in range((origin - first).days)
    ]

    trained = train_and_forecast(
        sales,
        build_training_features(sales),
        training_start=date(2025, 1, 1),
        origin=origin,
        num_boost_round=2,
    )

    by_day = {row.business_date: row for row in trained.forecasts}
    ordinary = by_day[date(2025, 12, 2)]
    assert trained.holiday_effects["thanksgiving"] == Decimal("0.7")
    assert by_day[thanksgiving_2025].p50 == ordinary.p50 * Decimal("0.7")
    assert by_day[thanksgiving_2025].p90 == ordinary.p90 * Decimal("0.7")
    assert by_day[date(2025, 11, 25)].p50 == ordinary.p50  # not an event: unchanged
