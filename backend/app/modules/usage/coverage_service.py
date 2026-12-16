# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""How much of a restaurant's recent sales its recipes cover, so ingredient numbers are never
silently low.

Dishes without a recipe add no ingredients, and powr cannot know which ingredients they would
have used. So the report counts their sales and their share of revenue over the 28 days up to
the last imported day, and when recipes cover less than 80% of that revenue every ingredient
is flagged as possibly low. (A per-ingredient figure would need the very recipes that are
missing.) Without revenue, plates are used instead.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.usage import coverage_repository as repository
from app.modules.usage.coverage_repository import SoldItem

COVERAGE_DAYS = 28
LOW_COVERAGE = Decimal("0.80")
SHARE_STEP = Decimal("0.0001")
TOP_UNMAPPED = 5


@dataclass(frozen=True)
class UnmappedDish:
    name: str
    plates: Decimal
    revenue: Decimal


@dataclass(frozen=True)
class RecipeCoverage:
    start: date
    end: date
    plates: Decimal
    unmapped_plates: Decimal
    revenue: Decimal
    unmapped_revenue: Decimal
    mapped_share: Decimal  # 0 to 1, of revenue (of plates when nothing has a price)
    low_coverage: bool  # recipes cover under 80%: every ingredient may be low
    top_unmapped: list[UnmappedDish]  # highest revenue first, to map next


def recipe_coverage(db: Session, *, restaurant_id: UUID) -> RecipeCoverage | None:
    """The coverage of the 28 days up to the last imported day, or None before any sale."""
    end = repository.last_sales_day(db, restaurant_id=restaurant_id)
    if end is None:
        return None
    start = end - timedelta(days=COVERAGE_DAYS - 1)
    items = repository.sold_items(db, restaurant_id=restaurant_id, start=start, end=end)
    return summarize(items, start=start, end=end)


def summarize(items: list[SoldItem], *, start: date, end: date) -> RecipeCoverage:
    unmapped = [item for item in items if not item.mapped]
    plates = sum((item.plates for item in items), Decimal(0))
    unmapped_plates = sum((item.plates for item in unmapped), Decimal(0))
    revenue = sum((item.revenue for item in items), Decimal(0))
    unmapped_revenue = sum((item.revenue for item in unmapped), Decimal(0))
    if revenue > 0:
        mapped_share = (revenue - unmapped_revenue) / revenue
    elif plates > 0:
        mapped_share = (plates - unmapped_plates) / plates
    else:
        mapped_share = Decimal(1)
    mapped_share = mapped_share.quantize(SHARE_STEP)
    top = sorted(unmapped, key=lambda item: (-item.revenue, -item.plates, item.name))
    return RecipeCoverage(
        start=start,
        end=end,
        plates=plates,
        unmapped_plates=unmapped_plates,
        revenue=revenue,
        unmapped_revenue=unmapped_revenue,
        mapped_share=mapped_share,
        low_coverage=mapped_share < LOW_COVERAGE,
        top_unmapped=[
            UnmappedDish(name=item.name, plates=item.plates, revenue=item.revenue)
            for item in top[:TOP_UNMAPPED]
        ],
    )
