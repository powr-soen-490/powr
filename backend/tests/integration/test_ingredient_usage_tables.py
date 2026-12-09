# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #184: db/19_ingredient_usage.sql, migrated up and down.

Each test runs in a throwaway database (see ``scratch_engine``), so nothing here touches a
developer's own data.
"""

import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import IntegrityError

from app.core.database import migrate_down, migrate_up
from tests.integration.helpers import add_restaurant, table_names

USAGE_TABLES = {"ingredient_usage", "ingredient_forecasts"}
DEC_4 = date(2026, 12, 4)


def add_ingredient(connection: Connection, restaurant_id: uuid.UUID) -> uuid.UUID:
    ingredient_id: uuid.UUID = connection.execute(
        text(
            "INSERT INTO ingredients (restaurant_id, name, kind, base_unit) "
            "VALUES (:restaurant_id, 'Feta', 'mass', 'g') RETURNING id"
        ),
        {"restaurant_id": restaurant_id},
    ).scalar_one()
    return ingredient_id


def add_menu_item(connection: Connection, restaurant_id: uuid.UUID) -> uuid.UUID:
    menu_item_id: uuid.UUID = connection.execute(
        text(
            "INSERT INTO menu_items (restaurant_id, provider, pos_item_id, name, currency) "
            "VALUES (:restaurant_id, 'TOAST', 'item-salad', 'Greek salad', 'USD') RETURNING id"
        ),
        {"restaurant_id": restaurant_id},
    ).scalar_one()
    return menu_item_id


def add_usage(
    connection: Connection,
    restaurant_id: uuid.UUID,
    menu_item_id: uuid.UUID,
    ingredient_id: uuid.UUID,
    quantity: str = "460",
) -> None:
    connection.execute(
        text(
            "INSERT INTO ingredient_usage (restaurant_id, business_date, menu_item_id, "
            "ingredient_id, quantity) VALUES (:restaurant_id, :day, :menu_item_id, "
            ":ingredient_id, :quantity)"
        ),
        {
            "restaurant_id": restaurant_id,
            "day": DEC_4,
            "menu_item_id": menu_item_id,
            "ingredient_id": ingredient_id,
            "quantity": Decimal(quantity),
        },
    )


def add_run(connection: Connection, restaurant_id: uuid.UUID) -> uuid.UUID:
    run_id: uuid.UUID = connection.execute(
        text(
            "INSERT INTO forecast_runs (restaurant_id, provider, status, model_version, "
            "hyperparameters, training_start, training_end) VALUES (:restaurant_id, 'TOAST', "
            "'done', 'xgb-quantile-1', '{}', '2025-12-01', '2026-12-03') RETURNING id"
        ),
        {"restaurant_id": restaurant_id},
    ).scalar_one()
    return run_id


def add_forecast(
    connection: Connection,
    restaurant_id: uuid.UUID,
    run_id: uuid.UUID,
    ingredient_id: uuid.UUID,
    quantiles: tuple[str, str, str] = ("480", "800", "1120"),
) -> None:
    p10, p50, p90 = (Decimal(value) for value in quantiles)
    connection.execute(
        text(
            "INSERT INTO ingredient_forecasts (restaurant_id, forecast_run_id, ingredient_id, "
            "business_date, p10, p50, p90) VALUES (:restaurant_id, :run_id, :ingredient_id, "
            ":day, :p10, :p50, :p90)"
        ),
        {
            "restaurant_id": restaurant_id,
            "run_id": run_id,
            "ingredient_id": ingredient_id,
            "day": DEC_4,
            "p10": p10,
            "p50": p50,
            "p90": p90,
        },
    )


def test_migration_runs_up_and_down_cleanly(scratch_engine: Engine) -> None:
    migrate_up(scratch_engine)
    migrate_up(scratch_engine)  # running it twice changes nothing
    assert table_names(scratch_engine) >= USAGE_TABLES

    migrate_down(scratch_engine)
    assert table_names(scratch_engine).isdisjoint(USAGE_TABLES)
    assert "restaurants" in table_names(scratch_engine)

    migrate_up(scratch_engine)
    assert table_names(scratch_engine) >= USAGE_TABLES


def test_migrating_again_keeps_saved_usage(scratch_engine: Engine) -> None:
    migrate_up(scratch_engine)
    with scratch_engine.begin() as connection:
        restaurant_id = add_restaurant(connection)
        add_usage(
            connection,
            restaurant_id,
            add_menu_item(connection, restaurant_id),
            add_ingredient(connection, restaurant_id),
        )

    migrate_up(scratch_engine)

    with scratch_engine.connect() as connection:
        rows = connection.execute(text("SELECT count(*) FROM ingredient_usage")).scalar_one()
    assert rows == 1


def test_usage_keeps_its_decimals(migrated: Connection) -> None:
    restaurant_id = add_restaurant(migrated)
    menu_item_id = add_menu_item(migrated, restaurant_id)
    ingredient_id = add_ingredient(migrated, restaurant_id)
    add_usage(migrated, restaurant_id, menu_item_id, ingredient_id, "0.35")

    saved = migrated.execute(text("SELECT quantity FROM ingredient_usage")).scalar_one()
    assert saved == Decimal("0.35")


def test_usage_cannot_be_negative(migrated: Connection) -> None:
    restaurant_id = add_restaurant(migrated)
    menu_item_id = add_menu_item(migrated, restaurant_id)
    ingredient_id = add_ingredient(migrated, restaurant_id)

    with pytest.raises(IntegrityError, match="ingredient_usage_quantity_check"):
        add_usage(migrated, restaurant_id, menu_item_id, ingredient_id, "-1")


def test_a_dish_uses_an_ingredient_once_per_day(migrated: Connection) -> None:
    restaurant_id = add_restaurant(migrated)
    menu_item_id = add_menu_item(migrated, restaurant_id)
    ingredient_id = add_ingredient(migrated, restaurant_id)
    add_usage(migrated, restaurant_id, menu_item_id, ingredient_id)

    with pytest.raises(IntegrityError, match="ingredient_usage_restaurant_id_business_date"):
        add_usage(migrated, restaurant_id, menu_item_id, ingredient_id)


def test_usage_must_use_the_restaurants_own_dish_and_ingredient(migrated: Connection) -> None:
    restaurant_id = add_restaurant(migrated)
    other_restaurant_id = add_restaurant(migrated, "Other Grill")
    menu_item_id = add_menu_item(migrated, restaurant_id)
    ingredient_id = add_ingredient(migrated, restaurant_id)

    with pytest.raises(IntegrityError, match="ingredient_usage_menu_item_id_restaurant_id"):
        add_usage(migrated, other_restaurant_id, menu_item_id, ingredient_id)


def test_deleting_a_dish_deletes_its_usage(migrated: Connection) -> None:
    restaurant_id = add_restaurant(migrated)
    menu_item_id = add_menu_item(migrated, restaurant_id)
    add_usage(migrated, restaurant_id, menu_item_id, add_ingredient(migrated, restaurant_id))

    migrated.execute(text("DELETE FROM menu_items WHERE id = :id"), {"id": menu_item_id})

    assert migrated.execute(text("SELECT count(*) FROM ingredient_usage")).scalar_one() == 0


@pytest.mark.parametrize(
    "quantiles",
    [("-1", "2", "3"), ("3", "2", "4"), ("1", "5", "4")],
    ids=["negative", "p10-above-p50", "p50-above-p90"],
)
def test_forecast_quantiles_must_be_nonnegative_and_ordered(
    migrated: Connection, quantiles: tuple[str, str, str]
) -> None:
    restaurant_id = add_restaurant(migrated)
    run_id = add_run(migrated, restaurant_id)
    ingredient_id = add_ingredient(migrated, restaurant_id)

    with pytest.raises(IntegrityError, match="ck_ingredient_forecasts_quantiles"):
        add_forecast(migrated, restaurant_id, run_id, ingredient_id, quantiles)


def test_an_ingredient_is_forecast_once_per_day_per_run(migrated: Connection) -> None:
    restaurant_id = add_restaurant(migrated)
    run_id = add_run(migrated, restaurant_id)
    ingredient_id = add_ingredient(migrated, restaurant_id)
    add_forecast(migrated, restaurant_id, run_id, ingredient_id)
    add_forecast(migrated, restaurant_id, add_run(migrated, restaurant_id), ingredient_id)

    with pytest.raises(IntegrityError, match="ingredient_forecasts_forecast_run_id_ingredient_id"):
        add_forecast(migrated, restaurant_id, run_id, ingredient_id)


def test_a_forecast_must_belong_to_a_run_of_the_same_restaurant(migrated: Connection) -> None:
    restaurant_id = add_restaurant(migrated)
    run_id = add_run(migrated, restaurant_id)
    other_restaurant_id = add_restaurant(migrated, "Other Grill")
    other_ingredient_id = add_ingredient(migrated, other_restaurant_id)

    with pytest.raises(IntegrityError, match="ingredient_forecasts_forecast_run_id_restaurant_id"):
        add_forecast(migrated, other_restaurant_id, run_id, other_ingredient_id)


def test_deleting_a_run_deletes_its_ingredient_forecasts(migrated: Connection) -> None:
    restaurant_id = add_restaurant(migrated)
    run_id = add_run(migrated, restaurant_id)
    add_forecast(migrated, restaurant_id, run_id, add_ingredient(migrated, restaurant_id))

    migrated.execute(text("DELETE FROM forecast_runs WHERE id = :id"), {"id": run_id})

    assert migrated.execute(text("SELECT count(*) FROM ingredient_forecasts")).scalar_one() == 0
