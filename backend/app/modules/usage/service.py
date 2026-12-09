# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Keeps each restaurant's saved ingredient usage in step with its sales and recipes.

Recomputing replaces the saved rows of the given days (and dish) with freshly worked-out
ones, so running it twice gives the same result. The rules for working usage out are in
``repository``.
"""

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.usage import repository

# Every day a sale can have: recomputing this range redoes the whole history.
ALL_DAYS = (date.min, date.max)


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
