# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Restaurant-wide holiday effects, learned from past years' sales.

A dish model sees each holiday once a year at most, too rarely to learn it, and a single
holiday flag mixes days when the restaurant is busier (the week after Christmas) with days when
it is quieter (Thanksgiving). Here every dish's sales are pooled: on each past occurrence of a
named event, the restaurant's total sales are compared with the same weekday in the weeks
before. The average ratio, shrunk toward 1 when only a few years are known, is the event's
effect: the factor its forecasts are multiplied by.
"""

from collections import defaultdict
from collections.abc import Mapping
from datetime import date, timedelta
from decimal import Decimal

from app.modules.forecasting.features import holiday_event
from app.modules.forecasting.repository import DailyDishSales

# How far back past occurrences are looked for: about three of each event.
HOLIDAY_HISTORY_DAYS = 3 * 366
BASELINE_WEEKS = 4
MIN_BASELINE_DAYS = 2


def estimate_holiday_effects(history: list[DailyDishSales], *, before: date) -> dict[str, Decimal]:
    """Each event's effect, from its occurrences in history before the given day only.

    A day with no sales at all is taken as closed and ignored: a closure is the restaurant's
    decision, not demand, and the next year's day may be open. An event whose occurrences all
    lack a baseline (no open, ordinary same weekday in the 4 weeks before) has no effect.
    """
    totals: dict[date, Decimal] = defaultdict(Decimal)
    for row in history:
        if row.business_date < before:
            totals[row.business_date] += row.quantity
    open_days = {day: total for day, total in totals.items() if total > 0}

    ratios: dict[str, dict[int, list[Decimal]]] = defaultdict(lambda: defaultdict(list))
    for day, total in open_days.items():
        event = holiday_event(day)
        baseline = _baseline(open_days, day) if event else None
        if event and baseline:
            ratios[event][day.year].append(total / baseline)

    effects: dict[str, Decimal] = {}
    for event, by_year in ratios.items():
        values = [ratio for year_ratios in by_year.values() for ratio in year_ratios]
        mean = sum(values, Decimal(0)) / len(values)
        # One year counts half, two years two thirds: one odd year should not set the effect.
        weight = Decimal(len(by_year)) / (len(by_year) + 1)
        effects[event] = 1 + weight * (mean - 1)
    return effects


def _baseline(open_days: Mapping[date, Decimal], day: date) -> Decimal | None:
    """Mean sales on the same weekday in the weeks before, leaving out closed and event days."""
    previous = [
        open_days[earlier]
        for earlier in (day - timedelta(weeks=weeks) for weeks in range(1, BASELINE_WEEKS + 1))
        if earlier in open_days and holiday_event(earlier) is None
    ]
    if len(previous) < MIN_BASELINE_DAYS:
        return None
    return sum(previous, Decimal(0)) / len(previous)
