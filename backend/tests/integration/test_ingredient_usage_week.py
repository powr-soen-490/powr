# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Issue #184: a week of imported sales plus one recipe gives the expected daily usage.

The recorded Toast week (Nov 9 to 15) is imported through a fake Toast, the busiest dish that
was sold with a modifier gets a recipe, and the saved usage is checked against the same rule
worked out in plain Python from the imported lines.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.modules.pos import import_service
from app.modules.usage.service import recompute_dish_after_recipe_change
from tests.integration.helpers import add_toast_connection
from tests.integration.test_sales_import_job import NOW, fake_toast, recorded_day, run
from tests.integration.usage_helpers import Kitchen, ModifierLine

WEEK = [date(2026, 11, day) for day in range(9, 16)]
MAPPED_AT = datetime(2026, 11, 20, tzinfo=UTC)
FETA, EXTRA_FETA = Decimal(40), Decimal(30)
TOMATO, LESS_TOMATO = Decimal(80), Decimal(100)  # removes more than a plate has


@pytest.fixture
def sessions(migrated_engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=migrated_engine)


@pytest.fixture
def db(sessions: sessionmaker[Session]) -> Iterator[Session]:
    with sessions() as session:
        yield session


def import_week(db: Session, sessions: sessionmaker[Session]) -> uuid.UUID:
    restaurant_id: uuid.UUID = db.execute(
        text("INSERT INTO restaurants (name) VALUES ('Mykonos Grill') RETURNING id")
    ).scalar_one()
    add_toast_connection(db, restaurant_id)
    db.commit()
    job = import_service.start_import(
        db, restaurant_id=restaurant_id, start_date=WEEK[0], end_date=WEEK[-1], now=NOW
    )
    done = run(sessions, job, fake_toast(*(recorded_day(day) for day in WEEK)))
    assert done.status == "done"
    return restaurant_id


def busiest_dish_with_a_modifier(db: Session, restaurant_id: uuid.UUID) -> tuple[str, str]:
    """The (POS item, POS modifier) pair sold together most often in the week."""
    row = db.execute(
        text("""
            SELECT line.pos_item_id, chosen ->> 'pos_item_id' AS modifier
            FROM sales_order_lines AS line
            CROSS JOIN LATERAL jsonb_array_elements(line.modifiers) AS chosen
            JOIN menu_modifiers AS mm
              ON mm.restaurant_id = line.restaurant_id
             AND mm.pos_modifier_id = chosen ->> 'pos_item_id'
            WHERE line.restaurant_id = :restaurant_id AND NOT line.is_voided
            GROUP BY 1, 2 ORDER BY count(*) DESC, 1, 2 LIMIT 1
        """),
        {"restaurant_id": restaurant_id},
    ).one()
    return row.pos_item_id, row.modifier


def expected_usage(
    db: Session, restaurant_id: uuid.UUID, pos_item_id: str, pos_modifier_id: str
) -> dict[tuple[date, str], Decimal]:
    """The rule, line by line: 40 g feta and 80 g tomato a plate; the modifier adds 30 g feta
    and removes 100 g tomato each time it is chosen; a line never goes below none."""
    lines = db.execute(
        text("""
            SELECT line.business_date, line.quantity, line.modifiers
            FROM sales_order_lines AS line
            JOIN sales_orders AS o ON o.id = line.sales_order_id
            WHERE line.restaurant_id = :restaurant_id AND line.pos_item_id = :item
              AND NOT line.is_voided AND NOT o.is_mock
        """),
        {"restaurant_id": restaurant_id, "item": pos_item_id},
    )
    usage: defaultdict[tuple[date, str], Decimal] = defaultdict(Decimal)
    for day, plates, modifiers in lines:
        chosen = sum(
            (Decimal(m["quantity"]) for m in modifiers if m["pos_item_id"] == pos_modifier_id),
            Decimal(0),
        )
        usage[day, "Feta"] += plates * FETA + chosen * EXTRA_FETA
        usage[day, "Tomato"] += max(plates * TOMATO - chosen * LESS_TOMATO, Decimal(0))
    return {key: quantity for key, quantity in usage.items() if quantity > 0}


def test_a_week_of_sales_and_one_recipe_give_the_expected_daily_usage(
    db: Session, sessions: sessionmaker[Session]
) -> None:
    restaurant_id = import_week(db, sessions)
    pos_item_id, pos_modifier_id = busiest_dish_with_a_modifier(db, restaurant_id)
    dish_id, modifier_id = db.execute(
        text("""
            SELECT mi.id, mm.id FROM menu_items AS mi, menu_modifiers AS mm
            WHERE mi.restaurant_id = :restaurant_id AND mi.pos_item_id = :item
              AND mm.restaurant_id = :restaurant_id AND mm.pos_modifier_id = :modifier
        """),
        {"restaurant_id": restaurant_id, "item": pos_item_id, "modifier": pos_modifier_id},
    ).one()
    kitchen = Kitchen(db, restaurant_id)
    feta, tomato = kitchen.ingredient("Feta"), kitchen.ingredient("Tomato")
    kitchen.version(
        dish_id,
        MAPPED_AT,
        {feta: str(FETA), tomato: str(TOMATO)},
        (
            ModifierLine(modifier_id, feta, "add", str(EXTRA_FETA)),
            ModifierLine(modifier_id, tomato, "remove", str(LESS_TOMATO)),
        ),
    )

    recompute_dish_after_recipe_change(
        db, restaurant_id=restaurant_id, menu_item_id=dish_id, version_start=MAPPED_AT
    )

    names = {feta: "Feta", tomato: "Tomato"}
    saved = {
        (day, names[ingredient]): quantity
        for (day, _dish, ingredient), quantity in kitchen.usage().items()
    }
    expected = expected_usage(db, restaurant_id, pos_item_id, pos_modifier_id)
    assert saved == expected
    assert {day for day, _name in saved} <= set(WEEK)
    assert len({day for day, _name in saved}) >= 5  # the dish sold on most days of the week
