# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #205: db/15_pos_connection_credentials.sql moves the POS logins
from pos_credentials into pos_connections, migrated up and down.

Each test runs in a throwaway database on the DATABASE_URL server, so migrating down never
touches a developer's own data. Skipped when that user cannot create databases.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import Connection, Engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.core.database import migrate_down, migrate_up
from tests.integration.helpers import add_restaurant, add_toast_connection, table_names

LOGIN_COLUMNS = {"client_id", "client_secret", "access_token", "expires_at", "needs_reconnect"}
EXPIRES_AT = datetime(2026, 11, 17, 20, 0, tzinfo=UTC)


def connection_columns(engine: Engine) -> set[str]:
    return {column["name"] for column in inspect(engine).get_columns("pos_connections")}


def add_location(db: Connection, restaurant_id: uuid.UUID, provider: str = "TOAST") -> None:
    """A connection as it was before the merge: a location and no login."""
    db.execute(
        text(
            "INSERT INTO pos_connections (restaurant_id, provider, location_id) "
            "VALUES (:restaurant_id, :provider, 'guid')"
        ),
        {"restaurant_id": restaurant_id, "provider": provider},
    )


def logins(engine: Engine) -> dict[str, dict[str, Any]]:
    with engine.connect() as db:
        rows = db.execute(
            text(
                "SELECT r.name, c.provider, c.client_id, c.client_secret, c.access_token,"
                " c.expires_at, c.needs_reconnect"
                " FROM pos_connections c JOIN restaurants r ON r.id = c.restaurant_id"
            )
        ).mappings()
        return {row["name"]: dict(row) for row in rows}


def test_the_logins_move_in_and_out_on_an_empty_database(scratch_engine: Engine) -> None:
    migrate_up(scratch_engine)
    migrate_up(scratch_engine)  # db/15_pos_connection_credentials.sql can run again
    assert connection_columns(scratch_engine) >= LOGIN_COLUMNS
    assert "pos_credentials" not in table_names(scratch_engine)

    migrate_down(scratch_engine)
    migrate_down(scratch_engine)  # nothing left to undo, still no error
    assert connection_columns(scratch_engine).isdisjoint(LOGIN_COLUMNS)
    assert {"restaurant_id", "provider", "location_id"} <= connection_columns(scratch_engine)
    assert "pos_credentials" in table_names(scratch_engine)

    migrate_up(scratch_engine)
    assert connection_columns(scratch_engine) >= LOGIN_COLUMNS
    assert "pos_credentials" not in table_names(scratch_engine)


def test_every_connected_restaurant_gets_a_copy_of_the_shared_login(
    scratch_engine: Engine,
) -> None:
    migrate_up(scratch_engine)
    migrate_down(scratch_engine)
    with scratch_engine.begin() as db:
        for name in ("Mykonos Grill", "Athens Grill"):
            add_location(db, add_restaurant(db, name))
        # Connected to a POS with no saved login: it could never reach the POS.
        add_location(db, add_restaurant(db, "Square Cafe"), provider="SQUARE")
        add_restaurant(db, "Not connected")
        db.execute(
            text(
                "INSERT INTO pos_credentials"
                " (pos_name, client_id, client_secret, access_token, expires_at, needs_reconnect)"
                " VALUES ('TOAST', 'shared', 'encrypted-secret', 'encrypted-token', :expires_at,"
                " TRUE)"
            ),
            {"expires_at": EXPIRES_AT},
        )

    migrate_up(scratch_engine)

    moved = logins(scratch_engine)
    assert set(moved) == {"Mykonos Grill", "Athens Grill"}
    for login in moved.values():
        assert login == {
            "name": login["name"],
            "provider": "TOAST",
            "client_id": "shared",
            "client_secret": "encrypted-secret",
            "access_token": "encrypted-token",
            "expires_at": EXPIRES_AT,
            "needs_reconnect": True,
        }
    assert "pos_credentials" not in table_names(scratch_engine)

    migrate_up(scratch_engine)  # running again changes nothing
    assert logins(scratch_engine) == moved


def test_a_login_saved_before_needs_reconnect_existed_moves_too(scratch_engine: Engine) -> None:
    migrate_up(scratch_engine)
    migrate_down(scratch_engine)
    with scratch_engine.begin() as db:
        add_location(db, add_restaurant(db, "Mykonos Grill"))
        db.execute(text("ALTER TABLE pos_credentials DROP COLUMN needs_reconnect"))
        db.execute(
            text(
                "INSERT INTO pos_credentials (pos_name, client_id, client_secret)"
                " VALUES ('TOAST', 'old', 'encrypted-secret')"
            )
        )

    migrate_up(scratch_engine)

    login = logins(scratch_engine)["Mykonos Grill"]
    assert (login["client_id"], login["needs_reconnect"]) == ("old", False)


def test_rolling_back_keeps_one_login_per_provider(scratch_engine: Engine) -> None:
    migrate_up(scratch_engine)
    with scratch_engine.begin() as db:
        add_toast_connection(db, add_restaurant(db, "Mykonos Grill"), client_id="first")
        add_toast_connection(db, add_restaurant(db, "Athens Grill"), client_id="newest")
        db.execute(
            text(
                "UPDATE pos_connections SET created_at = created_at + interval '1 hour'"
                " WHERE client_id = 'newest'"
            )
        )

    migrate_down(scratch_engine)

    with scratch_engine.connect() as db:
        saved = db.execute(text("SELECT pos_name, client_id FROM pos_credentials")).all()
        locations = db.execute(text("SELECT count(*) FROM pos_connections")).scalar_one()
    assert [tuple(row) for row in saved] == [("TOAST", "newest")]
    assert locations == 2

    migrate_up(scratch_engine)
    assert {login["client_id"] for login in logins(scratch_engine).values()} == {"newest"}


def test_a_connection_needs_a_login(migrated: Connection) -> None:
    with pytest.raises(IntegrityError, match="client_id"):
        add_location(migrated, add_restaurant(migrated))


def test_a_restaurant_has_at_most_one_connection_per_provider(migrated: Connection) -> None:
    restaurant_id = add_restaurant(migrated)
    add_toast_connection(migrated, restaurant_id)
    add_toast_connection(migrated, add_restaurant(migrated, "Other Grill"))

    with pytest.raises(IntegrityError, match="restaurant_id_provider"):
        add_toast_connection(migrated, restaurant_id, client_id="second")
