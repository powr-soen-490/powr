# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Everything the Forecast page shows about ingredients, in one read: each ingredient's usage
over the 30 days up to the last imported day, the latest 14-day ingredient forecast, the
dishes the ingredient went into, and how much of recent sales the recipes cover.

Ingredients come most needed first: by forecast total, then by recent usage.
"""

import logging
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging_config import describe_database_error
from app.modules.usage import coverage_service
from app.modules.usage import read_repository as repository
from app.modules.usage.coverage_repository import last_sales_day
from app.modules.usage.coverage_service import RecipeCoverage
from app.modules.usage.read_repository import DayForecast, DayUsage, DishUsage, Run
from app.modules.usage.service import UsageStorageError

logger = logging.getLogger(__name__)

HISTORY_DAYS = 30
TOP_DISHES = 5


@dataclass(frozen=True)
class IngredientUsage:
    id: UUID
    name: str
    kind: str
    base_unit: str
    history: list[DayUsage]  # days with usage only
    forecast: list[DayForecast]
    dishes: list[DishUsage]  # over the history days, most first


@dataclass(frozen=True)
class UsageOverview:
    history_start: date | None
    history_end: date | None  # the last imported day
    run: Run | None
    coverage: RecipeCoverage | None
    ingredients: list[IngredientUsage]


def usage_overview(db: Session, *, restaurant_id: UUID) -> UsageOverview:
    try:
        return _overview(db, restaurant_id)
    except SQLAlchemyError as error:
        logger.error("Could not read ingredient usage: %s", describe_database_error(error))
        raise UsageStorageError from error


def _overview(db: Session, restaurant_id: UUID) -> UsageOverview:
    end = last_sales_day(db, restaurant_id=restaurant_id)
    start = None if end is None else end - timedelta(days=HISTORY_DAYS - 1)
    history: list[DayUsage] = []
    dishes: list[DishUsage] = []
    if start is not None and end is not None:
        history = repository.daily_usage(db, restaurant_id=restaurant_id, start=start, end=end)
        dishes = repository.usage_by_dish(db, restaurant_id=restaurant_id, start=start, end=end)
    run = repository.latest_run(db, restaurant_id=restaurant_id)
    forecast = (
        [] if run is None else repository.forecast(db, restaurant_id=restaurant_id, run_id=run.id)
    )

    history_by = _group(history)
    dishes_by = _group(dishes)
    forecast_by = _group(forecast)
    found = repository.ingredients(
        db, restaurant_id=restaurant_id, ids=set(history_by) | set(forecast_by)
    )
    ingredients = [
        IngredientUsage(
            id=ingredient.id,
            name=ingredient.name,
            kind=ingredient.kind,
            base_unit=ingredient.base_unit,
            history=history_by[ingredient.id],
            forecast=forecast_by[ingredient.id],
            dishes=dishes_by[ingredient.id][:TOP_DISHES],
        )
        for ingredient in found
    ]
    ingredients.sort(key=_most_needed_first)
    return UsageOverview(
        history_start=start,
        history_end=end,
        run=run,
        coverage=coverage_service.recipe_coverage(db, restaurant_id=restaurant_id),
        ingredients=ingredients,
    )


def _group[T: (DayUsage, DishUsage, DayForecast)](rows: list[T]) -> defaultdict[UUID, list[T]]:
    grouped: defaultdict[UUID, list[T]] = defaultdict(list)
    for row in rows:
        grouped[row.ingredient_id].append(row)
    return grouped


def _most_needed_first(ingredient: IngredientUsage) -> tuple[Decimal, Decimal, str]:
    forecast = sum((day.p50 for day in ingredient.forecast), Decimal(0))
    used = sum((day.quantity for day in ingredient.history), Decimal(0))
    return (-forecast, -used, ingredient.name.lower())
