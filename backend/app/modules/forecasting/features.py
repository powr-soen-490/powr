# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Calendar, price, and leakage-safe time-series features for daily dish demand."""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from functools import cache

from app.modules.forecasting.repository import DailyDishSales

type FeatureValue = int | Decimal | None

LAGS = (1, 7, 14, 28)
ROLLING_WINDOWS = (7, 28)
# The longest lag or rolling window: the history a day's features need before it.
FEATURE_HISTORY_DAYS = max(*LAGS, *ROLLING_WINDOWS)


@dataclass(frozen=True)
class TrainingFeatureRow:
    item_id: str
    item_name: str
    business_date: date
    target: Decimal
    features: dict[str, FeatureValue]


def build_training_features(rows: list[DailyDishSales]) -> list[TrainingFeatureRow]:
    """Build numeric features from each item's observed daily history.

    Lags and rolling means use only preceding calendar days. A lag or rolling mean is None
    unless its entire preceding interval is present in imported coverage.
    """
    grouped: dict[str, list[DailyDishSales]] = defaultdict(list)
    for row in rows:
        grouped[row.item_id].append(row)

    features: list[TrainingFeatureRow] = []
    for item_rows in grouped.values():
        item_rows.sort(key=lambda row: row.business_date)
        history: dict[date, Decimal] = {}
        for row in item_rows:
            if row.business_date in history:
                raise ValueError(f"Duplicate training date for item {row.item_id!r}.")
            features.append(
                TrainingFeatureRow(
                    item_id=row.item_id,
                    item_name=row.item_name,
                    business_date=row.business_date,
                    target=row.quantity,
                    features=features_for_day(row, history),
                )
            )
            history[row.business_date] = row.quantity

    return sorted(features, key=lambda row: (row.item_id, row.business_date))


def features_for_day(
    row: DailyDishSales, history: Mapping[date, Decimal]
) -> dict[str, FeatureValue]:
    """Features for one day, from the quantities sold on earlier days (row's own excluded)."""
    day = row.business_date
    values: dict[str, FeatureValue] = {
        f"day_of_week_{weekday}": int(day.weekday() == weekday) for weekday in range(7)
    }
    values.update({f"month_{month:02}": int(day.month == month) for month in range(1, 13)})
    season = _season(day.month)
    values.update(
        {f"season_{name}": int(name == season) for name in ("winter", "spring", "summer", "fall")}
    )
    values["is_us_holiday"] = int(_is_holiday(day, florida=False))
    values["is_florida_holiday"] = int(_is_holiday(day, florida=True))
    values["price"] = row.price

    for lag in LAGS:
        values[f"lag_{lag}"] = history.get(day - timedelta(days=lag))
    for window in ROLLING_WINDOWS:
        previous_days = [
            history.get(day - timedelta(days=offset)) for offset in range(1, window + 1)
        ]
        values[f"rolling_mean_{window}"] = (
            sum((quantity for quantity in previous_days if quantity is not None), Decimal(0))
            / window
            if all(quantity is not None for quantity in previous_days)
            else None
        )
    return values


def _season(month: int) -> str:
    if month in (12, 1, 2):
        return "winter"
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    return "fall"


@cache
def _holidays_for_year(year: int, *, florida: bool) -> set[date]:
    holiday_dates = _florida_holidays(year) if florida else _us_holidays(year)
    return _with_observed_dates(holiday_dates)


def _us_holidays(year: int) -> set[date]:
    holidays = {
        date(year, 1, 1),
        _nth_weekday(year, 1, 0, 3),
        _nth_weekday(year, 2, 0, 3),
        _last_weekday(year, 5, 0),
        date(year, 7, 4),
        _nth_weekday(year, 9, 0, 1),
        _nth_weekday(year, 10, 0, 2),
        date(year, 11, 11),
        _nth_weekday(year, 11, 3, 4),
        date(year, 12, 25),
    }
    if year >= 2021:
        holidays.add(date(year, 6, 19))
    return holidays


def _florida_holidays(year: int) -> set[date]:
    thanksgiving = _nth_weekday(year, 11, 3, 4)
    return {
        date(year, 1, 1),
        _nth_weekday(year, 1, 0, 3),
        _last_weekday(year, 5, 0),
        date(year, 7, 4),
        _nth_weekday(year, 9, 0, 1),
        date(year, 11, 11),
        thanksgiving,
        thanksgiving + timedelta(days=1),
        date(year, 12, 25),
    }


def _with_observed_dates(holidays: set[date]) -> set[date]:
    observed = set(holidays)
    for holiday in holidays:
        if holiday.weekday() == 5:
            observed.add(holiday - timedelta(days=1))
        elif holiday.weekday() == 6:
            observed.add(holiday + timedelta(days=1))
    return observed


def _nth_weekday(year: int, month: int, weekday: int, occurrence: int) -> date:
    first = date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + timedelta(days=offset + 7 * (occurrence - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    next_month = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    last = next_month - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _is_holiday(day: date, *, florida: bool) -> bool:
    return any(
        day in _holidays_for_year(year, florida=florida)
        for year in (day.year - 1, day.year, day.year + 1)
    )


def is_holiday(day: date) -> bool:
    """A US federal or Florida holiday, including the weekday observed for a weekend one."""
    return _is_holiday(day, florida=False) or _is_holiday(day, florida=True)


def holiday_event(day: date) -> str | None:
    """The named event a restaurant's demand may react to on this day, or None.

    Events are on their actual dates, not the observed weekday: diners celebrate on the day.
    Dec 26-30 share one event, the week between Christmas and New Year's Eve.
    """
    return _events_for_year(day.year).get(day)


@cache
def _events_for_year(year: int) -> dict[date, str]:
    thanksgiving = _nth_weekday(year, 11, 3, 4)
    events = {
        date(year, 1, 1): "new_years_day",
        _nth_weekday(year, 1, 0, 3): "martin_luther_king_day",
        date(year, 2, 14): "valentines_day",
        _nth_weekday(year, 2, 0, 3): "presidents_day",
        _nth_weekday(year, 5, 6, 2): "mothers_day",
        _last_weekday(year, 5, 0): "memorial_day",
        _nth_weekday(year, 6, 6, 3): "fathers_day",
        date(year, 7, 4): "independence_day",
        _nth_weekday(year, 9, 0, 1): "labor_day",
        _nth_weekday(year, 10, 0, 2): "columbus_day",
        date(year, 10, 31): "halloween",
        date(year, 11, 11): "veterans_day",
        thanksgiving: "thanksgiving",
        thanksgiving + timedelta(days=1): "day_after_thanksgiving",
        date(year, 12, 24): "christmas_eve",
        date(year, 12, 25): "christmas",
        date(year, 12, 31): "new_years_eve",
    }
    if year >= 2021:
        events.setdefault(date(year, 6, 19), "juneteenth")
    for day in range(26, 31):
        events[date(year, 12, day)] = "christmas_to_new_year"
    return events
