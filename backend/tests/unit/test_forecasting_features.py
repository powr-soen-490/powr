# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Calendar and historical demand features for forecasting."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.modules.forecasting.features import build_training_features, is_holiday
from app.modules.forecasting.repository import DailyDishSales


def sales_rows(
    start: date, quantities: list[int], *, item_id: str = "dish"
) -> list[DailyDishSales]:
    return [
        DailyDishSales(
            item_id=item_id,
            item_name="Test Dish",
            business_date=start + timedelta(days=index),
            quantity=Decimal(quantity),
            price=Decimal("12.50"),
        )
        for index, quantity in enumerate(quantities)
    ]


def test_calendar_and_price_features_are_numeric() -> None:
    row = build_training_features(sales_rows(date(2024, 6, 19), [5]))[0]

    assert row.features["day_of_week_2"] == 1
    assert sum(row.features[f"day_of_week_{day}"] or 0 for day in range(7)) == 1
    assert row.features["month_06"] == 1
    assert row.features["season_summer"] == 1
    assert row.features["is_us_holiday"] == 1
    assert row.features["is_florida_holiday"] == 0
    assert row.features["price"] == Decimal("12.50")
    assert row.target == Decimal("5")


@pytest.mark.parametrize(
    ("day", "us_holiday", "florida_holiday"),
    [
        (date(2026, 11, 27), 0, 1),
        (date(2021, 7, 5), 1, 1),
        (date(2022, 12, 26), 1, 1),
        (date(2021, 6, 18), 1, 0),
    ],
)
def test_us_and_florida_holiday_flags(day: date, us_holiday: int, florida_holiday: int) -> None:
    row = build_training_features(sales_rows(day, [1]))[0]

    assert row.features["is_us_holiday"] == us_holiday
    assert row.features["is_florida_holiday"] == florida_holiday
    assert is_holiday(day) is bool(us_holiday or florida_holiday)


def test_an_ordinary_day_is_not_a_holiday() -> None:
    assert is_holiday(date(2026, 12, 2)) is False


def test_lags_and_rolling_means_use_only_complete_prior_days() -> None:
    rows = sales_rows(date(2026, 1, 1), list(range(1, 31)))
    result = build_training_features(rows)
    features = result[-1].features

    assert features["lag_1"] == Decimal("29")
    assert features["lag_7"] == Decimal("23")
    assert features["lag_14"] == Decimal("16")
    assert features["lag_28"] == Decimal("2")
    assert features["rolling_mean_7"] == Decimal("26")
    assert features["rolling_mean_28"] == Decimal("15.5")
    assert result[0].features["lag_1"] is None
    assert result[0].features["rolling_mean_7"] is None


def test_missing_coverage_breaks_lags_and_rolling_windows() -> None:
    rows = sales_rows(date(2026, 1, 1), list(range(1, 11)))
    rows.remove(rows[5])

    result = build_training_features(rows)
    after_gap = next(row for row in result if row.business_date == date(2026, 1, 7))

    assert after_gap.features["lag_1"] is None
    assert after_gap.features["rolling_mean_7"] is None


def test_duplicate_item_days_are_rejected() -> None:
    row = sales_rows(date(2026, 1, 1), [1])[0]

    with pytest.raises(ValueError, match="Duplicate training date"):
        build_training_features([row, row])
