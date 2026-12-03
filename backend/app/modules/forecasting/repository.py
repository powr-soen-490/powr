# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Database reads used to build forecasting training data."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class DailyDishSales:
    item_id: str
    item_name: str
    business_date: date
    quantity: Decimal
    price: Decimal | None


def training_sales(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    start_date: date,
    end_date: date,
) -> list[DailyDishSales]:
    """Return one row per active dish and confirmed imported day from its first sale onward."""
    rows = db.execute(
        text("""
            WITH coverage AS (
                SELECT DISTINCT dates.business_date::date AS business_date
                FROM sync_jobs AS job
                CROSS JOIN LATERAL generate_series(
                    GREATEST(job.start_date, :start_date)::timestamp,
                    LEAST(job.last_completed_date, :end_date)::timestamp,
                    interval '1 day'
                ) AS dates(business_date)
                WHERE job.restaurant_id = :restaurant_id AND job.provider = :provider
                  AND job.last_completed_date IS NOT NULL
                  AND job.start_date <= :end_date AND job.last_completed_date >= :start_date
            ),
            dish_history AS (
                SELECT item.pos_item_id AS item_id, item.name AS item_name, item.price,
                       min(line.business_date) AS first_sale_date
                FROM menu_items AS item
                JOIN sales_order_lines AS line
                  ON line.restaurant_id = item.restaurant_id
                 AND line.pos_item_id = item.pos_item_id
                JOIN sales_orders AS order_row
                  ON order_row.id = line.sales_order_id
                 AND order_row.restaurant_id = line.restaurant_id
                WHERE item.restaurant_id = :restaurant_id AND item.provider = :provider
                  AND item.is_active AND NOT item.is_mock
                  AND order_row.provider = :provider AND NOT order_row.is_mock
                  AND NOT line.is_voided
                GROUP BY item.pos_item_id, item.name, item.price
            ),
            daily_sales AS (
                SELECT item.pos_item_id AS item_id, item.name AS item_name, item.price,
                       line.business_date, sum(line.quantity) AS quantity
                FROM menu_items AS item
                JOIN sales_order_lines AS line
                  ON line.restaurant_id = item.restaurant_id
                 AND line.pos_item_id = item.pos_item_id
                JOIN sales_orders AS order_row
                  ON order_row.id = line.sales_order_id
                 AND order_row.restaurant_id = line.restaurant_id
                JOIN coverage ON coverage.business_date = line.business_date
                WHERE item.restaurant_id = :restaurant_id AND item.provider = :provider
                  AND item.is_active AND NOT item.is_mock
                  AND order_row.provider = :provider AND NOT order_row.is_mock
                  AND NOT line.is_voided
                GROUP BY item.pos_item_id, item.name, item.price, line.business_date
            )
            SELECT dish.item_id, dish.item_name, coverage.business_date, dish.price,
                   coalesce(daily_sales.quantity, 0) AS quantity
            FROM dish_history AS dish
            JOIN coverage ON coverage.business_date >= dish.first_sale_date
            LEFT JOIN daily_sales
              ON daily_sales.item_id = dish.item_id
             AND daily_sales.business_date = coverage.business_date
            ORDER BY dish.item_id, coverage.business_date
        """),
        {
            "restaurant_id": restaurant_id,
            "provider": provider,
            "start_date": start_date,
            "end_date": end_date,
        },
    )
    return [
        DailyDishSales(
            item_id=row[0],
            item_name=row[1],
            business_date=row[2],
            price=row[3],
            quantity=row[4],
        )
        for row in rows
    ]
