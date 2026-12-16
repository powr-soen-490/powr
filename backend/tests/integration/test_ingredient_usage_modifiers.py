# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #184: modifiers and substitutions in ingredient usage."""

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.modules.usage.service import ALL_DAYS, recompute_usage
from tests.integration.helpers import add_restaurant
from tests.integration.usage_helpers import Kitchen, ModifierLine, Sold

DEC_4 = date(2026, 12, 4)
NOON_DEC_4 = datetime(2026, 12, 4, 12, tzinfo=UTC)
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


def test_extra_feta_adds_to_the_recipe(kitchen: Kitchen) -> None:
    """The issue's example: 10 salads at 40 g feta, 2 with extra feta (+30 g) = 460 g."""
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    extra_feta = kitchen.modifier("extra-feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"}, (ModifierLine(extra_feta, feta, "add", "30"),))
    kitchen.sell("salad", NOON_DEC_4, "8")
    kitchen.sell("salad", NOON_DEC_4, "2", modifiers=(Sold("extra-feta", "2"),))

    recompute_all(kitchen)

    assert kitchen.usage() == {(DEC_4, salad, feta): Decimal("460")}


def test_a_modifiers_quantity_is_for_the_whole_line(kitchen: Kitchen) -> None:
    """Toast sends 3 plates with extra feta as one modifier of quantity 3, not 3 x 3."""
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    extra_feta = kitchen.modifier("extra-feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"}, (ModifierLine(extra_feta, feta, "add", "30"),))
    kitchen.sell("salad", NOON_DEC_4, "3", modifiers=(Sold("extra-feta", "3"),))

    recompute_all(kitchen)

    assert kitchen.usage() == {(DEC_4, salad, feta): Decimal("210")}  # 3 x 40 + 3 x 30


def test_a_substitution_removes_one_ingredient_and_adds_another(kitchen: Kitchen) -> None:
    gyro = kitchen.dish("gyro")
    pita = kitchen.ingredient("Pita", "count", "each")
    rice = kitchen.ingredient("Rice")
    rice_instead = kitchen.modifier("rice-instead-of-pita")
    kitchen.version(
        gyro,
        LONG_AGO,
        {pita: "1"},
        (
            ModifierLine(rice_instead, pita, "remove", "1"),
            ModifierLine(rice_instead, rice, "add", "150"),
        ),
    )
    kitchen.sell("gyro", NOON_DEC_4, "3")
    kitchen.sell("gyro", NOON_DEC_4, "1", modifiers=(Sold("rice-instead-of-pita"),))

    recompute_all(kitchen)

    assert kitchen.usage() == {
        (DEC_4, gyro, pita): Decimal("3"),
        (DEC_4, gyro, rice): Decimal("150"),
    }


def test_removing_more_than_the_recipe_has_never_goes_below_none(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    onion = kitchen.ingredient("Red onion")
    no_onion = kitchen.modifier("no-onion")
    kitchen.version(
        salad, LONG_AGO, {onion: "20"}, (ModifierLine(no_onion, onion, "remove", "30"),)
    )
    kitchen.sell("salad", NOON_DEC_4, "1", modifiers=(Sold("no-onion"),))  # 20 - 30 -> 0
    kitchen.sell("salad", NOON_DEC_4, "1")  # 20

    recompute_all(kitchen)

    assert kitchen.usage() == {(DEC_4, salad, onion): Decimal("20")}


def test_a_day_where_every_plate_left_an_ingredient_out_saves_no_row(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    onion = kitchen.ingredient("Red onion")
    no_onion = kitchen.modifier("no-onion")
    kitchen.version(
        salad, LONG_AGO, {onion: "20"}, (ModifierLine(no_onion, onion, "remove", "20"),)
    )
    kitchen.sell("salad", NOON_DEC_4, "2", modifiers=(Sold("no-onion", "2"),))

    recompute_all(kitchen)

    assert kitchen.usage() == {}


def test_a_modifier_without_lines_adds_nothing(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.modifier("extra-dressing")  # in the POS, never mapped
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    kitchen.sell("salad", NOON_DEC_4, "1", modifiers=(Sold("extra-dressing"),))

    recompute_all(kitchen)

    assert kitchen.usage() == {(DEC_4, salad, feta): Decimal("40")}


def test_a_modifier_uses_the_lines_of_the_version_in_effect(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    extra_feta = kitchen.modifier("extra-feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"}, (ModifierLine(extra_feta, feta, "add", "30"),))
    kitchen.version(
        salad,
        datetime(2026, 12, 4, 15, tzinfo=UTC),
        {feta: "40"},
        (ModifierLine(extra_feta, feta, "add", "50"),),
    )
    kitchen.sell("salad", NOON_DEC_4, "1", modifiers=(Sold("extra-feta"),))  # old: +30
    kitchen.sell(
        "salad", datetime(2026, 12, 4, 18, tzinfo=UTC), "1", modifiers=(Sold("extra-feta"),)
    )

    recompute_all(kitchen)

    assert kitchen.usage() == {(DEC_4, salad, feta): Decimal("160")}  # 40 + 30 + 40 + 50


def test_another_restaurants_modifier_with_the_same_pos_id_is_ignored(
    db: Session, kitchen: Kitchen
) -> None:
    other = Kitchen(db, add_restaurant(db, "Other Grill"))
    other.modifier("extra-feta")
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    kitchen.sell("salad", NOON_DEC_4, "1", modifiers=(Sold("extra-feta"),))

    recompute_all(kitchen)

    assert kitchen.usage() == {(DEC_4, salad, feta): Decimal("40")}
