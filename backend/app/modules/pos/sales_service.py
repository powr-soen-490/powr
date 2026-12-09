# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Sales summaries: imported sales per business day, and totals of POS sale lines."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import TypedDict
from uuid import UUID

from sqlalchemy.orm import Session

from app.integrations.pos.models import SaleLine
from app.modules.pos import sales_repository
from app.modules.pos.credential_service import TOAST
from app.modules.pos.sales_repository import DailySales


class DailyAggregation(TypedDict):
    items: Decimal
    revenue: Decimal
    orders: set[str]


@dataclass(frozen=True)
class SalesAggregation:
    daily: dict[str, DailyAggregation]
    total_orders: int
    total_items: Decimal
    total_revenue: Decimal


def aggregate_sales(
    lines: Iterable[SaleLine], start_date: date, end_date: date
) -> SalesAggregation:
    """Summarize non-voided lines within the inclusive business-date window."""
    daily: dict[str, DailyAggregation] = {}
    for line in lines:
        if line.is_voided or not start_date <= line.business_date <= end_date:
            continue
        stat = daily.setdefault(
            str(line.business_date),
            DailyAggregation(items=Decimal("0"), revenue=Decimal("0"), orders=set()),
        )
        stat["items"] += line.quantity
        stat["revenue"] += line.price or Decimal("0")
        stat["orders"].add(line.order_id)
    order_ids: set[str] = set()
    for stat in daily.values():
        order_ids.update(stat["orders"])
    return SalesAggregation(
        daily=daily,
        total_orders=len(order_ids),
        total_items=sum((stat["items"] for stat in daily.values()), Decimal("0")),
        total_revenue=sum((stat["revenue"] for stat in daily.values()), Decimal("0")),
    )


@dataclass(frozen=True)
class SalesSummary:
    daily: list[DailySales]
    total_orders: int
    total_items: Decimal
    total_revenue: Decimal


def get_sales_summary(
    db: Session, *, restaurant_id: UUID, start_date: date, end_date: date
) -> SalesSummary:
    """Imported Toast sales per business day; empty until an import has saved some."""
    daily = sales_repository.daily_sales(
        db, restaurant_id=restaurant_id, provider=TOAST, start_date=start_date, end_date=end_date
    )
    return SalesSummary(
        daily=daily,
        # An order belongs to one business day, so adding the days counts each order once.
        total_orders=sum(day.orders for day in daily),
        total_items=sum((day.items for day in daily), Decimal("0")),
        total_revenue=sum((day.revenue for day in daily), Decimal("0")),
    )
