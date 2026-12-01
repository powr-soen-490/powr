# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #194: db/09_drop_unused_schema.sql removes unused schema."""

from sqlalchemy import Engine, inspect, text

from app.core.database import migrate_up
from tests.integration.helpers import table_names


def ingredient_columns(engine: Engine) -> set[str]:
    return {column["name"] for column in inspect(engine).get_columns("ingredients")}


def test_a_new_database_has_no_unused_schema(scratch_engine: Engine) -> None:
    migrate_up(scratch_engine)
    assert "pos_integrations" not in table_names(scratch_engine)
    assert "current_stock_on_hand" not in ingredient_columns(scratch_engine)
    assert "safety_stock_ratio" in ingredient_columns(scratch_engine)


def test_an_older_database_loses_the_unused_schema(scratch_engine: Engine) -> None:
    migrate_up(scratch_engine)
    # What 01_init.sql used to create.
    with scratch_engine.begin() as connection:
        connection.execute(
            text("CREATE TABLE pos_integrations (id UUID PRIMARY KEY, provider VARCHAR(50))")
        )
        connection.execute(
            text("ALTER TABLE ingredients ADD COLUMN current_stock_on_hand NUMERIC(10, 2)")
        )

    migrate_up(scratch_engine)
    migrate_up(scratch_engine)  # running it again changes nothing

    assert "pos_integrations" not in table_names(scratch_engine)
    assert "current_stock_on_hand" not in ingredient_columns(scratch_engine)
