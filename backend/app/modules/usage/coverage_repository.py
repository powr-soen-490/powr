# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Reads of how much of a restaurant's recent sales its recipes cover. Read-only.

A sold dish counts as mapped when it has any recipe version, the same rule as the usage (the
first version also covers earlier sales). Sales of POS items missing from the menu count as
unmapped. Same sales rule as the rest of powr: voided lines and generated (mock) orders are
left out, refunded lines count as sold.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class SoldItem:
    name: str
    mapped: bool
    plates: Decimal
    revenue: Decimal


def last_sales_day(db: Session, *, restaurant_id: UUID) -> date | None:
    """The latest business day with a counted sale, or None before any import."""
    day: date | None = db.execute(
        text("""
            SELECT max(line.business_date)
            FROM sales_order_lines AS line
            JOIN sales_orders AS o
              ON o.id = line.sales_order_id AND o.restaurant_id = line.restaurant_id
            WHERE line.restaurant_id = :restaurant_id AND NOT line.is_voided AND NOT o.is_mock
        """),
        {"restaurant_id": restaurant_id},
    ).scalar_one()
    return day


def sold_items(db: Session, *, restaurant_id: UUID, start: date, end: date) -> list[SoldItem]:
    """Each POS item sold from start to end (inclusive): plates, revenue and whether mapped."""
    rows = db.execute(
        text("""
            SELECT max(line.item_name) AS name,
                   EXISTS (
                       SELECT 1 FROM recipes AS r
                       WHERE r.restaurant_id = :restaurant_id AND r.menu_item_id = mi.id
                   ) AS mapped,
                   sum(line.quantity) AS plates,
                   coalesce(sum(line.price), 0) AS revenue
            FROM sales_order_lines AS line
            JOIN sales_orders AS o
              ON o.id = line.sales_order_id AND o.restaurant_id = line.restaurant_id
            LEFT JOIN menu_items AS mi
              ON mi.restaurant_id = line.restaurant_id AND mi.provider = o.provider
             AND mi.pos_item_id = line.pos_item_id
            WHERE line.restaurant_id = :restaurant_id
              AND line.business_date BETWEEN :start AND :end
              AND NOT line.is_voided AND NOT o.is_mock
            GROUP BY o.provider, line.pos_item_id, mi.id
        """),
        {"restaurant_id": restaurant_id, "start": start, "end": end},
    )
    return [SoldItem(**row._asdict()) for row in rows]
