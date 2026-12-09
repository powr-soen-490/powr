# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Database writes of ingredient usage. Nothing here commits.

Usage = dishes sold x the recipe version in effect when each order was opened. Quantities are
in the ingredient's base unit. Same sales rule as the rest of powr: voided lines and generated
(mock) orders are left out, refunded lines count as sold (the food was made).

Which version counts: each version is in effect from its effective_from until the next one
starts. A dish's first version also covers every earlier sale, because recipes can only start
now or later and the imported history comes before any recipe. This rule does not depend on
today's date, so saved usage never goes stale just because time passed.
"""

from datetime import date
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


def delete_usage(
    db: Session, *, restaurant_id: UUID, start: date, end: date, menu_item_id: UUID | None
) -> None:
    """Delete the saved usage from start to end (inclusive), of one dish or of every dish."""
    db.execute(
        _DELETE_USAGE,
        {"restaurant_id": restaurant_id, "start": start, "end": end, "item": menu_item_id},
    )


def insert_usage(
    db: Session, *, restaurant_id: UUID, start: date, end: date, menu_item_id: UUID | None
) -> int:
    """Work out and save the usage from start to end (inclusive), of one dish or of every
    dish. Returns the number of rows saved. Delete those days' rows first."""
    result = db.execute(
        _INSERT_USAGE,
        {"restaurant_id": restaurant_id, "start": start, "end": end, "item": menu_item_id},
    )
    return int(result.rowcount)  # type: ignore[attr-defined]


_DELETE_USAGE = text("""
    DELETE FROM ingredient_usage
    WHERE restaurant_id = :restaurant_id AND business_date BETWEEN :start AND :end
      AND (CAST(:item AS uuid) IS NULL OR menu_item_id = :item)
""")

_INSERT_USAGE = text("""
    WITH versions AS (
        SELECT r.menu_item_id, v.id AS version_id,
               CASE WHEN row_number() OVER w = 1 THEN '-infinity'::timestamptz
                    ELSE v.effective_from END AS valid_from,
               coalesce(lead(v.effective_from) OVER w, 'infinity'::timestamptz) AS valid_to
        FROM recipes AS r
        JOIN recipe_versions AS v ON v.recipe_id = r.id AND v.restaurant_id = r.restaurant_id
        WHERE r.restaurant_id = :restaurant_id
          AND (CAST(:item AS uuid) IS NULL OR r.menu_item_id = :item)
        WINDOW w AS (PARTITION BY r.menu_item_id ORDER BY v.effective_from)
    ),
    sold AS (
        SELECT line.business_date, mi.id AS menu_item_id, line.quantity, v.version_id
        FROM sales_order_lines AS line
        JOIN sales_orders AS o
          ON o.id = line.sales_order_id AND o.restaurant_id = line.restaurant_id
        JOIN menu_items AS mi
          ON mi.restaurant_id = line.restaurant_id AND mi.provider = o.provider
         AND mi.pos_item_id = line.pos_item_id
        JOIN versions AS v
          ON v.menu_item_id = mi.id
         AND o.opened_at >= v.valid_from AND o.opened_at < v.valid_to
        WHERE line.restaurant_id = :restaurant_id
          AND line.business_date BETWEEN :start AND :end
          AND NOT line.is_voided AND NOT o.is_mock
    )
    INSERT INTO ingredient_usage
        (restaurant_id, business_date, menu_item_id, ingredient_id, quantity)
    SELECT :restaurant_id, sold.business_date, sold.menu_item_id, line.ingredient_id,
           round(sum(sold.quantity * line.quantity), 4)
    FROM sold
    JOIN recipe_lines AS line ON line.recipe_version_id = sold.version_id
    GROUP BY sold.business_date, sold.menu_item_id, line.ingredient_id
""")
