# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #184: sales of dishes without a recipe are reported, never
dropped silently, and low recipe coverage is flagged."""

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.modules.usage.coverage_service import UnmappedDish, recipe_coverage
from tests.integration.helpers import add_restaurant
from tests.integration.usage_helpers import Kitchen

LAST_DAY = datetime(2026, 12, 9, 12, tzinfo=UTC)
LONG_AGO = datetime(2024, 1, 1, tzinfo=UTC)


@pytest.fixture
def db(migrated_engine: Engine) -> Iterator[Session]:
    with Session(migrated_engine) as session:
        yield session


@pytest.fixture
def kitchen(db: Session) -> Kitchen:
    return Kitchen(db, add_restaurant(db))


def map_dish(kitchen: Kitchen, pos_item_id: str) -> None:
    kitchen.version(kitchen.dish(pos_item_id), LONG_AGO, {kitchen.ingredient(pos_item_id): "1"})


def test_nothing_to_report_before_any_sale(kitchen: Kitchen) -> None:
    assert recipe_coverage(kitchen.db, restaurant_id=kitchen.restaurant_id) is None


def test_unmapped_sales_are_counted_with_their_revenue_share(kitchen: Kitchen) -> None:
    map_dish(kitchen, "salad")
    kitchen.dish("spanakopita")  # no recipe yet
    kitchen.sell("salad", LAST_DAY, "10", price="90.00")
    kitchen.sell("spanakopita", LAST_DAY, "2", price="10.00")
    kitchen.sell("unknown-item", LAST_DAY, "1")  # not on the menu: unmapped, no price

    coverage = recipe_coverage(kitchen.db, restaurant_id=kitchen.restaurant_id)

    assert coverage is not None
    assert (coverage.start, coverage.end) == (date(2026, 11, 12), date(2026, 12, 9))
    assert (coverage.plates, coverage.unmapped_plates) == (Decimal(13), Decimal(3))
    assert (coverage.revenue, coverage.unmapped_revenue) == (Decimal(100), Decimal(10))
    assert coverage.mapped_share == Decimal("0.9")
    assert coverage.low_coverage is False
    assert coverage.top_unmapped == [
        UnmappedDish(name="spanakopita", plates=Decimal(2), revenue=Decimal(10)),
        UnmappedDish(name="unknown-item", plates=Decimal(1), revenue=Decimal(0)),
    ]


def test_coverage_under_80_percent_is_flagged(kitchen: Kitchen) -> None:
    map_dish(kitchen, "salad")
    kitchen.dish("gyro")
    kitchen.sell("salad", LAST_DAY, "1", price="79.99")
    kitchen.sell("gyro", LAST_DAY, "1", price="20.01")

    coverage = recipe_coverage(kitchen.db, restaurant_id=kitchen.restaurant_id)

    assert coverage is not None
    assert coverage.mapped_share == Decimal("0.7999")
    assert coverage.low_coverage is True


def test_only_the_last_28_days_counted_voided_and_generated_sales_left_out(
    kitchen: Kitchen,
) -> None:
    map_dish(kitchen, "salad")
    kitchen.dish("gyro")
    kitchen.sell("salad", LAST_DAY, "1", price="10.00")
    kitchen.sell("gyro", datetime(2026, 11, 11, 12, tzinfo=UTC), "9", price="90.00")  # too old
    kitchen.sell("gyro", LAST_DAY, "9", price="90.00", voided=True)
    kitchen.sell("gyro", LAST_DAY, "9", price="90.00", mock=True)
    kitchen.sell("gyro", datetime(2026, 11, 12, 12, tzinfo=UTC), "1", price="10.00")  # day 1

    coverage = recipe_coverage(kitchen.db, restaurant_id=kitchen.restaurant_id)

    assert coverage is not None
    assert (coverage.unmapped_plates, coverage.unmapped_revenue) == (Decimal(1), Decimal(10))
    assert coverage.mapped_share == Decimal("0.5")


def test_without_prices_plates_are_compared(kitchen: Kitchen) -> None:
    map_dish(kitchen, "salad")
    kitchen.dish("gyro")
    kitchen.sell("salad", LAST_DAY, "3")
    kitchen.sell("gyro", LAST_DAY, "1")

    coverage = recipe_coverage(kitchen.db, restaurant_id=kitchen.restaurant_id)

    assert coverage is not None
    assert coverage.mapped_share == Decimal("0.75")
    assert coverage.low_coverage is True


def test_a_dish_mapped_today_covers_its_older_sales(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    kitchen.version(salad, datetime(2026, 12, 20, tzinfo=UTC), {kitchen.ingredient("Feta"): "40"})
    kitchen.sell("salad", LAST_DAY, "4", price="40.00")

    coverage = recipe_coverage(kitchen.db, restaurant_id=kitchen.restaurant_id)

    assert coverage is not None
    assert coverage.mapped_share == Decimal(1)
    assert coverage.top_unmapped == []


def test_another_restaurants_sales_are_not_counted(db: Session, kitchen: Kitchen) -> None:
    other = Kitchen(db, add_restaurant(db, "Other Grill"))
    other.dish("gyro")
    other.sell("gyro", LAST_DAY, "50", price="500.00")
    map_dish(kitchen, "salad")
    kitchen.sell("salad", LAST_DAY, "1", price="10.00")

    coverage = recipe_coverage(kitchen.db, restaurant_id=kitchen.restaurant_id)

    assert coverage is not None
    assert coverage.mapped_share == Decimal(1)
