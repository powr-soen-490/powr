# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #205: db/14_restaurant_profile.sql, migrated up and down.

Each test runs in a throwaway database on the DATABASE_URL server, so migrating down never
touches a developer's own data. Skipped when that user cannot create databases.
"""

import pytest
from sqlalchemy import Connection, Engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.core.database import migrate_down, migrate_up
from tests.integration.helpers import add_restaurant

PROFILE_COLUMNS = {
    "phone_number",
    "time_zone",
    "currency",
    "onboarding_completed_at",
    "archived_at",
}


def restaurant_columns(engine: Engine) -> set[str]:
    return {column["name"] for column in inspect(engine).get_columns("restaurants")}


def test_columns_are_added_and_removed_on_an_empty_database(scratch_engine: Engine) -> None:
    migrate_up(scratch_engine)
    migrate_up(scratch_engine)  # db/14_restaurant_profile.sql can run again
    assert restaurant_columns(scratch_engine) >= PROFILE_COLUMNS

    migrate_down(scratch_engine)
    migrate_down(scratch_engine)  # nothing left to undo, still no error
    columns = restaurant_columns(scratch_engine)
    assert columns.isdisjoint(PROFILE_COLUMNS)
    assert {"id", "name", "address_line1"} <= columns  # down keeps the older columns

    migrate_up(scratch_engine)
    assert restaurant_columns(scratch_engine) >= PROFILE_COLUMNS


def test_existing_restaurants_keep_their_data_when_the_columns_are_added(
    scratch_engine: Engine,
) -> None:
    migrate_up(scratch_engine)
    migrate_down(scratch_engine)
    with scratch_engine.begin() as connection:
        restaurant_id = add_restaurant(connection, "Mykonos Grill")

    migrate_up(scratch_engine)

    with scratch_engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT name, phone_number, time_zone, currency, onboarding_completed_at, "
                "archived_at FROM restaurants WHERE id = :id"
            ),
            {"id": restaurant_id},
        ).one()
    assert tuple(row) == ("Mykonos Grill", None, None, None, None, None)


@pytest.mark.parametrize("currency", ["cad", "CA", "C1D", ""])
def test_database_refuses_a_currency_that_is_not_three_capital_letters(
    migrated: Connection, currency: str
) -> None:
    restaurant_id = add_restaurant(migrated)
    with pytest.raises(IntegrityError, match="ck_restaurants_currency"):
        migrated.execute(
            text("UPDATE restaurants SET currency = :currency WHERE id = :id"),
            {"currency": currency, "id": restaurant_id},
        )


def test_constraint_script_is_safe_to_run_again(migrated_engine: Engine) -> None:
    migrate_up(migrated_engine)
    with migrated_engine.connect() as connection:
        constraints = connection.execute(
            text("SELECT count(*) FROM pg_constraint WHERE conname = 'ck_restaurants_currency'")
        ).scalar_one()
    assert constraints == 1
