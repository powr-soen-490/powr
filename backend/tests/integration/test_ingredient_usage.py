# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #184: dish sales x recipe versions = saved ingredient usage."""

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.modules.usage.service import (
    ALL_DAYS,
    recompute_dish_after_recipe_change,
    recompute_usage,
)
from tests.integration.helpers import add_restaurant
from tests.integration.usage_helpers import Kitchen

DEC_4 = date(2026, 12, 4)
DEC_5 = date(2026, 12, 5)
NOON_DEC_4 = datetime(2026, 12, 4, 12, tzinfo=UTC)
NOON_DEC_5 = datetime(2026, 12, 5, 12, tzinfo=UTC)
LONG_AGO = datetime(2024, 1, 1, tzinfo=UTC)


@pytest.fixture
def db(migrated_engine: Engine) -> Iterator[Session]:
    with Session(migrated_engine) as session:
        yield session


@pytest.fixture
def kitchen(db: Session) -> Kitchen:
    return Kitchen(db, add_restaurant(db))


def recompute_all(kitchen: Kitchen) -> None:
    start, end = ALL_DAYS
    recompute_usage(kitchen.db, restaurant_id=kitchen.restaurant_id, start=start, end=end)


def test_usage_is_dishes_sold_times_the_recipe(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta, tomato = kitchen.ingredient("Feta"), kitchen.ingredient("Tomato")
    kitchen.version(salad, LONG_AGO, {feta: "40", tomato: "80"})
    kitchen.sell("salad", NOON_DEC_4, "6")
    kitchen.sell("salad", NOON_DEC_4, "4")

    recompute_all(kitchen)

    assert kitchen.usage() == {
        (DEC_4, salad, feta): Decimal("400"),
        (DEC_4, salad, tomato): Decimal("800"),
    }


def test_each_dish_and_day_gets_its_own_row(kitchen: Kitchen) -> None:
    salad, gyro = kitchen.dish("salad"), kitchen.dish("gyro")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    kitchen.version(gyro, LONG_AGO, {feta: "15"})
    kitchen.sell("salad", NOON_DEC_4, "10")
    kitchen.sell("gyro", NOON_DEC_4, "4")
    kitchen.sell("salad", NOON_DEC_5, "1")

    recompute_all(kitchen)

    assert kitchen.usage() == {
        (DEC_4, salad, feta): Decimal("400"),
        (DEC_4, gyro, feta): Decimal("60"),
        (DEC_5, salad, feta): Decimal("40"),
    }


def test_weighed_sales_keep_their_decimals(kitchen: Kitchen) -> None:
    olives = kitchen.dish("olives-by-weight")
    oil = kitchen.ingredient("Olive oil", "volume", "ml")
    kitchen.version(olives, LONG_AGO, {oil: "12.5"})
    kitchen.sell("olives-by-weight", NOON_DEC_4, "0.35")

    recompute_all(kitchen)

    assert kitchen.usage() == {(DEC_4, olives, oil): Decimal("4.375")}


def test_voided_lines_and_generated_orders_do_not_count(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    kitchen.sell("salad", NOON_DEC_4)
    kitchen.sell("salad", NOON_DEC_4, voided=True)
    kitchen.sell("salad", NOON_DEC_4, mock=True)

    recompute_all(kitchen)

    assert kitchen.usage() == {(DEC_4, salad, feta): Decimal("40")}


def test_dishes_without_a_recipe_use_nothing(kitchen: Kitchen) -> None:
    kitchen.dish("soda")
    kitchen.sell("soda", NOON_DEC_4, "12")

    recompute_all(kitchen)

    assert kitchen.usage() == {}


def test_a_sale_uses_the_version_in_effect_when_its_order_opened(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    kitchen.version(salad, datetime(2026, 12, 5, 15, tzinfo=UTC), {feta: "50"})
    kitchen.sell("salad", datetime(2026, 12, 5, 14, 59, 59, tzinfo=UTC))  # just before
    kitchen.sell("salad", datetime(2026, 12, 5, 15, tzinfo=UTC))  # the very second it starts

    recompute_all(kitchen)

    assert kitchen.usage() == {(DEC_5, salad, feta): Decimal("90")}


def test_the_first_version_also_covers_earlier_sales(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, datetime(2026, 12, 9, tzinfo=UTC), {feta: "40"})  # mapped today
    kitchen.sell("salad", NOON_DEC_4)  # sold days before the recipe existed

    recompute_all(kitchen)

    assert kitchen.usage() == {(DEC_4, salad, feta): Decimal("40")}


def test_a_late_night_sale_counts_on_the_restaurants_day(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    kitchen.sell("salad", datetime(2026, 12, 5, 1, tzinfo=UTC), business_date=DEC_4)

    recompute_all(kitchen)

    assert kitchen.usage() == {(DEC_4, salad, feta): Decimal("40")}


def test_recomputing_twice_gives_the_same_rows(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    kitchen.sell("salad", NOON_DEC_4)

    recompute_all(kitchen)
    recompute_all(kitchen)

    assert kitchen.usage() == {(DEC_4, salad, feta): Decimal("40")}


def test_recomputing_some_days_leaves_the_others_alone(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    kitchen.sell("salad", NOON_DEC_4)
    recompute_all(kitchen)
    kitchen.sell("salad", NOON_DEC_4)  # imported later; Dec 4 is not recomputed
    kitchen.sell("salad", NOON_DEC_5)

    result = recompute_usage(
        kitchen.db, restaurant_id=kitchen.restaurant_id, start=DEC_5, end=DEC_5
    )

    assert result.rows == 1
    assert kitchen.usage() == {
        (DEC_4, salad, feta): Decimal("40"),
        (DEC_5, salad, feta): Decimal("40"),
    }


def test_recomputing_one_dish_leaves_the_other_dishes_alone(kitchen: Kitchen) -> None:
    salad, gyro = kitchen.dish("salad"), kitchen.dish("gyro")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    kitchen.version(gyro, LONG_AGO, {feta: "15"})
    kitchen.sell("salad", NOON_DEC_4)
    kitchen.sell("gyro", NOON_DEC_4)
    recompute_all(kitchen)
    kitchen.version(salad, datetime(2026, 12, 1, tzinfo=UTC), {feta: "50"})
    kitchen.version(gyro, datetime(2026, 12, 1, tzinfo=UTC), {feta: "20"})

    start, end = ALL_DAYS
    recompute_usage(
        kitchen.db, restaurant_id=kitchen.restaurant_id, start=start, end=end, menu_item_id=salad
    )

    assert kitchen.usage() == {
        (DEC_4, salad, feta): Decimal("50"),
        (DEC_4, gyro, feta): Decimal("15"),  # not recomputed yet
    }


def test_a_new_first_version_redoes_the_dishs_whole_history(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    mapped_today = datetime(2026, 12, 9, tzinfo=UTC)
    kitchen.version(salad, mapped_today, {feta: "40"})
    kitchen.sell("salad", datetime(2025, 3, 1, 12, tzinfo=UTC))

    recompute_dish_after_recipe_change(
        kitchen.db,
        restaurant_id=kitchen.restaurant_id,
        menu_item_id=salad,
        version_start=mapped_today,
    )

    assert kitchen.usage() == {(date(2025, 3, 1), salad, feta): Decimal("40")}


def test_a_recipe_change_redoes_only_the_days_from_its_start(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    kitchen.sell("salad", datetime(2026, 12, 1, 12, tzinfo=UTC))
    kitchen.sell("salad", datetime(2026, 12, 6, 12, tzinfo=UTC))
    recompute_all(kitchen)
    # Mark Dec 1, so the test can see whether it was redone.
    kitchen.db.execute(
        text("UPDATE ingredient_usage SET quantity = 999 WHERE business_date = '2026-12-01'")
    )
    change_starts = datetime(2026, 12, 5, 15, tzinfo=UTC)
    kitchen.version(salad, change_starts, {feta: "50"})

    result = recompute_dish_after_recipe_change(
        kitchen.db,
        restaurant_id=kitchen.restaurant_id,
        menu_item_id=salad,
        version_start=change_starts,
    )

    assert result.start == date(2026, 12, 3)  # two days of margin for late-night sales
    assert kitchen.usage() == {
        (date(2026, 12, 1), salad, feta): Decimal("999"),  # left alone
        (date(2026, 12, 6), salad, feta): Decimal("50"),
    }


def test_another_restaurants_sales_are_not_counted(db: Session, kitchen: Kitchen) -> None:
    other = Kitchen(db, add_restaurant(db, "Other Grill"))
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    other_salad = other.dish("salad")
    other.version(other_salad, LONG_AGO, {other.ingredient("Feta"): "99"})
    kitchen.sell("salad", NOON_DEC_4)
    other.sell("salad", NOON_DEC_4, "7")

    recompute_all(kitchen)

    assert kitchen.usage() == {(DEC_4, salad, feta): Decimal("40")}
    assert other.usage() == {}


def test_a_range_must_not_end_before_it_starts(kitchen: Kitchen) -> None:
    with pytest.raises(ValueError, match="start must not be after end"):
        recompute_usage(kitchen.db, restaurant_id=kitchen.restaurant_id, start=DEC_5, end=DEC_4)
