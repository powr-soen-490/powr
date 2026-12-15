# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Rolling-origin backtest of the dish models against seasonal-naive."""

import json
import random
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal
from itertools import pairwise
from typing import Any

import pytest

from app.modules.forecasting.backtest import run_backtest, seasonal_naive
from app.modules.forecasting.features import TrainingFeatureRow
from app.modules.forecasting.model import (
    FORECAST_HORIZON_DAYS,
    MIN_XGBOOST_HISTORY_DAYS,
    train_dish_models,
)
from app.modules.forecasting.repository import DailyDishSales

START = date(2026, 1, 5)  # a Monday
TRAIN_TARGET = "app.modules.forecasting.model.train_dish_models"


def sales(
    item_id: str,
    days: int,
    quantity: Callable[[int], Decimal],
    *,
    first_day: int = 0,
) -> list[DailyDishSales]:
    return [
        DailyDishSales(
            item_id=item_id,
            item_name=f"Dish {item_id}",
            business_date=START + timedelta(days=index),
            quantity=quantity(index),
            price=Decimal("10.00"),
        )
        for index in range(first_day, days)
    ]


def last_day(days: int) -> date:
    return START + timedelta(days=days - 1)


def test_origins_are_weekly_and_the_last_horizon_ends_on_the_last_day() -> None:
    days = 160
    history = sales("gyro", days, lambda index: Decimal(index % 7 + 1))

    result = run_backtest(history, num_boost_round=2)

    starts = [origin.first_forecast_date for origin in result.origins]
    assert len(starts) == 12
    assert all(later - earlier == timedelta(days=7) for earlier, later in pairwise(starts))
    assert starts[-1] + timedelta(days=FORECAST_HORIZON_DAYS - 1) == last_day(days)
    assert result.model.predictions == 12 * FORECAST_HORIZON_DAYS


def test_each_origin_trains_only_on_sales_before_it(monkeypatch: pytest.MonkeyPatch) -> None:
    windows: list[tuple[date, date]] = []
    train = train_dish_models

    def recording_train(rows: list[TrainingFeatureRow], **kwargs: Any) -> Any:
        windows.append(
            (min(row.business_date for row in rows), max(row.business_date for row in rows))
        )
        return train(rows, **kwargs)

    monkeypatch.setattr(TRAIN_TARGET, recording_train)
    history = sales("gyro", 160, lambda index: Decimal(index % 7 + 1))

    result = run_backtest(history, training_days=60, origins=3, num_boost_round=2)

    for origin, (first, last) in zip(result.origins, windows, strict=True):
        assert last == origin.first_forecast_date - timedelta(days=1)
        assert first == origin.first_forecast_date - timedelta(days=60)
        assert origin.training_start == first


def test_rows_before_training_start_are_only_feature_history(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    firsts: list[date] = []
    train = train_dish_models

    def recording_train(rows: list[TrainingFeatureRow], **kwargs: Any) -> Any:
        firsts.append(min(row.business_date for row in rows))
        return train(rows, **kwargs)

    monkeypatch.setattr(TRAIN_TARGET, recording_train)
    history = sales("gyro", 160, lambda index: Decimal(index % 7 + 1))

    run_backtest(history, training_start=START + timedelta(days=28), origins=2, num_boost_round=2)

    assert firsts == [START + timedelta(days=28)] * 2


def test_seasonal_naive_repeats_the_week_before_the_origin() -> None:
    origin = date(2026, 3, 2)
    quantities = {origin - timedelta(days=offset): Decimal(offset) for offset in range(1, 8)}

    forecasts = [
        seasonal_naive(quantities, origin, origin + timedelta(days=day)) for day in range(14)
    ]

    assert forecasts[:7] == [
        Decimal(7),
        Decimal(6),
        Decimal(5),
        Decimal(4),
        Decimal(3),
        Decimal(2),
        Decimal(1),
    ]
    assert forecasts[7:] == forecasts[:7]
    assert seasonal_naive({}, origin, origin) is None


def test_metrics_match_hand_computed_values_on_a_trend() -> None:
    """Sales grow by one a day. Repeating the week before the origin is 7 short in the first
    forecast week and 14 short in the second; every week-over-week change in training is 7."""
    days = MIN_XGBOOST_HISTORY_DAYS + FORECAST_HORIZON_DAYS + 10
    history = sales("gyro", days, lambda index: Decimal(index))

    result = run_backtest(history, origins=1, num_boost_round=2)

    actual_total = sum(Decimal(index) for index in range(days - FORECAST_HORIZON_DAYS, days))
    naive = result.seasonal_naive
    assert naive.wape == Decimal(7 * 7 + 14 * 7) / actual_total
    assert naive.bias == -naive.wape
    assert naive.mase == Decimal("1.5")  # mean error 10.5 over a scale of 7
    assert naive.predictions == FORECAST_HORIZON_DAYS
    assert result.origins[0].seasonal_naive_wape == naive.wape


def test_model_beats_seasonal_naive_on_noisy_weekly_demand() -> None:
    noise = random.Random(7)
    pattern = (4, 5, 5, 6, 9, 12, 8)

    def demand(scale: int) -> Callable[[int], Decimal]:
        return lambda index: Decimal(max(0, scale * pattern[index % 7] + noise.randint(-4, 4)))

    history = sales("gyro", 220, demand(3)) + sales("souvlaki", 220, demand(1))

    result = run_backtest(history, origins=4, num_boost_round=60)

    assert result.model.wape is not None and result.seasonal_naive.wape is not None
    assert result.model.wape < result.seasonal_naive.wape
    assert result.beats_seasonal_naive


def test_days_missing_from_history_are_not_scored() -> None:
    days = 100
    history = sales("gyro", days, lambda index: Decimal(index % 7 + 1)) + [
        row
        for row in sales("feta", days, lambda index: Decimal(2))
        if row.business_date != last_day(days) - timedelta(days=1)
    ]

    result = run_backtest(history, origins=1, num_boost_round=2)

    assert result.model.predictions == 2 * FORECAST_HORIZON_DAYS - 1
    assert result.seasonal_naive.predictions == result.model.predictions


def test_dishes_with_short_history_are_forecast_with_the_fallback() -> None:
    days = 100
    history = sales("gyro", days, lambda index: Decimal(index % 7 + 1)) + sales(
        "new-dish", days, lambda index: Decimal(3), first_day=days - 40
    )

    result = run_backtest(history, origins=1, num_boost_round=2)

    assert result.origins[0].items == 2
    assert result.origins[0].low_confidence_items == 1
    assert result.model.predictions == 2 * FORECAST_HORIZON_DAYS


def test_constant_sales_are_left_out_of_mase_only() -> None:
    history = sales("feta", 100, lambda index: Decimal(2))

    result = run_backtest(history, origins=1, num_boost_round=2)

    assert result.seasonal_naive.wape == Decimal(0)
    assert result.seasonal_naive.mase is None
    assert result.seasonal_naive.mase_skipped_item_origins == 1


def test_metrics_summary_is_json_ready() -> None:
    history = sales("gyro", 100, lambda index: Decimal(index % 7 + 1))

    summary = run_backtest(history, origins=2, num_boost_round=2).as_metrics()

    decoded = json.loads(json.dumps(summary))
    assert decoded["backtest"]["origins"] == 2
    assert decoded["backtest"]["last_forecast_date"] == last_day(100).isoformat()
    assert isinstance(decoded["model"]["wape"], str)
    assert len(decoded["per_origin"]) == 2


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"origins": 0}, "origins"),
        ({"training_days": 0}, "training_days"),
        ({"origins": 12}, "needs at least 147 days"),
    ],
)
def test_invalid_settings_or_too_little_history_are_rejected(
    kwargs: dict[str, Any], message: str
) -> None:
    history = sales("gyro", 100, lambda index: Decimal(1))

    with pytest.raises(ValueError, match=message):
        run_backtest(history, num_boost_round=2, **kwargs)


def test_empty_history_is_rejected() -> None:
    with pytest.raises(ValueError, match="sales row"):
        run_backtest([])


def test_p90_coverage_is_the_share_of_scored_days_that_sold_at_most_the_p90() -> None:
    """On a steady upward trend a 2-round model stays near the training median, below every
    forecast day's actual sales: no day is covered. Seasonal naive has no P90."""
    days = MIN_XGBOOST_HISTORY_DAYS + FORECAST_HORIZON_DAYS + 10
    history = sales("gyro", days, lambda index: Decimal(index))

    result = run_backtest(history, origins=1, num_boost_round=2)

    assert result.model.p90_coverage == Decimal(0)
    assert result.seasonal_naive.p90_coverage is None
    assert result.as_metrics()["model"]["p90_coverage"] == "0"  # type: ignore[index]


def test_a_well_covering_p90_counts_every_day() -> None:
    days = MIN_XGBOOST_HISTORY_DAYS + FORECAST_HORIZON_DAYS + 7
    history = sales("gyro", days, lambda index: Decimal(5))

    result = run_backtest(history, origins=1, num_boost_round=50)

    assert result.model.p90_coverage == Decimal(1)
