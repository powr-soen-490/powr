# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Keeps each restaurant's saved ingredient usage in step with its sales and recipes.

Recomputing replaces the saved rows of the given days (and dish) with freshly worked-out
ones, so running it twice gives the same result. The rules for working usage out are in
``repository``.
"""

import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging_config import describe_database_error
from app.modules.usage import forecast_service, repository

logger = logging.getLogger(__name__)

# Every day a sale can have: recomputing this range redoes the whole history.
ALL_DAYS = (date.min, date.max)
BUSINESS_DAY_MARGIN = timedelta(days=2)


class UsageStorageError(Exception):
    """Ingredient usage could not be read or saved."""


@dataclass(frozen=True)
class Recomputed:
    start: date
    end: date
    menu_item_id: UUID | None  # None: every dish
    rows: int


def recompute_usage(
    db: Session,
    *,
    restaurant_id: UUID,
    start: date,
    end: date,
    menu_item_id: UUID | None = None,
) -> Recomputed:
    """Redo the usage from start to end (inclusive), of one dish or of every dish.

    Does not commit, so a caller can save it together with the change that made it necessary
    (an import, a recipe), or roll both back.
    """
    if start > end:
        raise ValueError("start must not be after end")
    repository.delete_usage(
        db, restaurant_id=restaurant_id, start=start, end=end, menu_item_id=menu_item_id
    )
    rows = repository.insert_usage(
        db, restaurant_id=restaurant_id, start=start, end=end, menu_item_id=menu_item_id
    )
    return Recomputed(start=start, end=end, menu_item_id=menu_item_id, rows=rows)


def recompute_all_usage(db: Session, *, restaurant_id: UUID) -> Recomputed:
    """Redo the restaurant's whole ingredient usage and the latest ingredient forecast, and
    save them. For owners who want to start clean; imports and recipe saves already keep them
    up to date."""
    start, end = ALL_DAYS
    try:
        result = recompute_usage(db, restaurant_id=restaurant_id, start=start, end=end)
        forecast_service.rebuild_latest_forecast(db, restaurant_id=restaurant_id)
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        logger.error("Could not recompute ingredient usage: %s", describe_database_error(error))
        raise UsageStorageError from error
    logger.info("Ingredient usage recomputed: %s rows", result.rows)
    return result


def recompute_dish_after_recipe_change(
    db: Session, *, restaurant_id: UUID, menu_item_id: UUID, version_start: datetime
) -> Recomputed:
    """Redo one dish's usage after a recipe version starting at version_start was saved.

    Sales before the version keep the older version, so only the days from its start are
    redone, unless it is now the dish's first version: the first version also covers every
    earlier sale, so the dish's whole history is redone. Does not commit.
    """
    if repository.has_version_before(
        db, restaurant_id=restaurant_id, menu_item_id=menu_item_id, moment=version_start
    ):
        # A sale's business day can be a day before its UTC date (a late-night sale, a
        # restaurant west of UTC); two days of margin cover both.
        start = version_start.date() - BUSINESS_DAY_MARGIN
    else:
        start = ALL_DAYS[0]
    return recompute_usage(
        db, restaurant_id=restaurant_id, start=start, end=ALL_DAYS[1], menu_item_id=menu_item_id
    )
