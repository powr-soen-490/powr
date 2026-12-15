# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Reads of saved ingredient usage and ingredient forecasts for the Forecast page. Read-only.
Quantities are in the ingredient's base unit."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class Run:
    id: UUID
    finished_at: datetime
    training_end: date


@dataclass(frozen=True)
class Ingredient:
    id: UUID
    name: str
    kind: str
    base_unit: str


@dataclass(frozen=True)
class DayUsage:
    ingredient_id: UUID
    business_date: date
    quantity: Decimal


@dataclass(frozen=True)
class DishUsage:
    ingredient_id: UUID
    dish_name: str
    quantity: Decimal


@dataclass(frozen=True)
class DayForecast:
    ingredient_id: UUID
    business_date: date
    p10: Decimal
    p50: Decimal
    p90: Decimal


def latest_run(db: Session, *, restaurant_id: UUID) -> Run | None:
    """The latest finished forecast run, the same one the dish forecast page shows."""
    row = db.execute(
        text("""
            SELECT id, finished_at, training_end FROM forecast_runs
            WHERE restaurant_id = :restaurant_id AND status = 'done'
            ORDER BY created_at DESC, id DESC LIMIT 1
        """),
        {"restaurant_id": restaurant_id},
    ).first()
    return None if row is None else Run(*row)


def daily_usage(db: Session, *, restaurant_id: UUID, start: date, end: date) -> list[DayUsage]:
    rows = db.execute(
        text("""
            SELECT ingredient_id, business_date, sum(quantity) AS quantity
            FROM ingredient_usage
            WHERE restaurant_id = :restaurant_id AND business_date BETWEEN :start AND :end
            GROUP BY ingredient_id, business_date
            ORDER BY ingredient_id, business_date
        """),
        {"restaurant_id": restaurant_id, "start": start, "end": end},
    )
    return [DayUsage(*row) for row in rows]


def usage_by_dish(db: Session, *, restaurant_id: UUID, start: date, end: date) -> list[DishUsage]:
    """Each ingredient's usage from start to end, per dish, most first."""
    rows = db.execute(
        text("""
            SELECT u.ingredient_id, mi.name, sum(u.quantity) AS quantity
            FROM ingredient_usage AS u
            JOIN menu_items AS mi ON mi.id = u.menu_item_id AND mi.restaurant_id = u.restaurant_id
            WHERE u.restaurant_id = :restaurant_id AND u.business_date BETWEEN :start AND :end
            GROUP BY u.ingredient_id, mi.id, mi.name
            ORDER BY u.ingredient_id, quantity DESC, mi.name
        """),
        {"restaurant_id": restaurant_id, "start": start, "end": end},
    )
    return [DishUsage(*row) for row in rows]


def forecast(db: Session, *, restaurant_id: UUID, run_id: UUID) -> list[DayForecast]:
    rows = db.execute(
        text("""
            SELECT ingredient_id, business_date, p10, p50, p90
            FROM ingredient_forecasts
            WHERE restaurant_id = :restaurant_id AND forecast_run_id = :run_id
            ORDER BY ingredient_id, business_date
        """),
        {"restaurant_id": restaurant_id, "run_id": run_id},
    )
    return [DayForecast(*row) for row in rows]


def ingredients(db: Session, *, restaurant_id: UUID, ids: set[UUID]) -> list[Ingredient]:
    if not ids:
        return []
    rows = db.execute(
        text("""
            SELECT id, name, kind, base_unit FROM ingredients
            WHERE restaurant_id = :restaurant_id AND id = ANY(:ids)
        """),
        {"restaurant_id": restaurant_id, "ids": list(ids)},
    )
    return [Ingredient(*row) for row in rows]
