# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Named holiday events and the restaurant-wide effects learned from past years."""

from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.modules.forecasting.features import holiday_event
from app.modules.forecasting.holiday_effects import estimate_holiday_effects
from app.modules.forecasting.repository import DailyDishSales

THANKSGIVING_2024 = date(2024, 11, 28)
THANKSGIVING_2025 = date(2025, 11, 27)


def daily_sales(
    first: date,
    last: date,
    quantity: Callable[[date], Decimal],
    *,
    item_id: str = "gyro",
) -> list[DailyDishSales]:
    return [
        DailyDishSales(
            item_id=item_id,
            item_name=item_id,
            business_date=first + timedelta(days=offset),
            quantity=quantity(first + timedelta(days=offset)),
            price=Decimal("9.95"),
        )
        for offset in range((last - first).days + 1)
    ]


def ten_except(dips: dict[date, Decimal]) -> Callable[[date], Decimal]:
    return lambda day: dips.get(day, Decimal(10))


@pytest.mark.parametrize(
    ("day", "event"),
    [
        (date(2025, 11, 27), "thanksgiving"),
        (date(2025, 11, 28), "day_after_thanksgiving"),
        (date(2025, 12, 24), "christmas_eve"),
        (date(2025, 12, 25), "christmas"),
        (date(2025, 12, 27), "christmas_to_new_year"),
        (date(2025, 12, 31), "new_years_eve"),
        (date(2026, 1, 1), "new_years_day"),
        (date(2026, 5, 10), "mothers_day"),
        (date(2026, 7, 4), "independence_day"),  # a Saturday: the event stays on the day
        (date(2022, 6, 19), "fathers_day"),  # also Juneteenth; one event per day
        (date(2026, 7, 3), None),  # the observed federal holiday is not a dining event
        (date(2026, 12, 2), None),
    ],
)
def test_holiday_events_are_named_on_their_actual_dates(day: date, event: str | None) -> None:
    assert holiday_event(day) == event


def test_one_past_year_moves_the_effect_halfway_to_its_ratio() -> None:
    history = daily_sales(
        date(2024, 10, 1), date(2024, 12, 20), ten_except({THANKSGIVING_2024: Decimal(4)})
    )

    effects = estimate_holiday_effects(history, before=date(2025, 1, 1))

    # sold 4 against a usual 10: a ratio of 0.4, shrunk halfway toward 1
    assert effects["thanksgiving"] == Decimal("0.7")
    assert effects["halloween"] == 1  # an ordinary day stays neutral


def test_two_past_years_average_their_ratios_and_count_two_thirds() -> None:
    dips = {THANKSGIVING_2024: Decimal(4), THANKSGIVING_2025: Decimal(6)}
    history = daily_sales(date(2024, 10, 1), date(2025, 12, 20), ten_except(dips))

    effects = estimate_holiday_effects(history, before=date(2026, 1, 1))

    assert effects["thanksgiving"] == 1 + Decimal(2) / 3 * (Decimal("0.5") - 1)


def test_occurrences_on_or_after_the_cutoff_are_not_used() -> None:
    history = daily_sales(
        date(2024, 10, 1), date(2024, 12, 20), ten_except({THANKSGIVING_2024: Decimal(4)})
    )

    assert "thanksgiving" not in estimate_holiday_effects(history, before=THANKSGIVING_2024)


def test_sales_of_all_dishes_are_pooled() -> None:
    first, last = date(2024, 10, 1), date(2024, 12, 20)
    history = daily_sales(
        first, last, ten_except({THANKSGIVING_2024: Decimal(0)}), item_id="gyro"
    ) + daily_sales(first, last, ten_except({THANKSGIVING_2024: Decimal(8)}), item_id="pita")

    effects = estimate_holiday_effects(history, before=date(2025, 1, 1))

    assert effects["thanksgiving"] == 1 + (Decimal("0.4") - 1) / 2  # 8 sold of a usual 20


def test_a_closed_day_teaches_nothing() -> None:
    history = daily_sales(
        date(2024, 10, 1), date(2024, 12, 20), ten_except({THANKSGIVING_2024: Decimal(0)})
    )

    assert "thanksgiving" not in estimate_holiday_effects(history, before=date(2025, 1, 1))


def test_an_occurrence_without_two_weeks_of_baseline_teaches_nothing() -> None:
    history = daily_sales(
        THANKSGIVING_2024 - timedelta(days=8),
        date(2024, 12, 20),
        ten_except({THANKSGIVING_2024: Decimal(4)}),
    )

    assert "thanksgiving" not in estimate_holiday_effects(history, before=date(2025, 1, 1))


def test_other_event_days_are_left_out_of_the_baseline() -> None:
    """New Year's Eve's baseline skips Christmas Eve, a week before it."""
    dips = {date(2024, 12, 24): Decimal(1), date(2024, 12, 31): Decimal(20)}
    history = daily_sales(date(2024, 11, 1), date(2025, 1, 5), ten_except(dips))

    effects = estimate_holiday_effects(history, before=date(2025, 1, 6))

    assert effects["new_years_eve"] == Decimal("1.5")  # 20 against 10, shrunk halfway
