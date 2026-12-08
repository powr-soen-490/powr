# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issues #39 and #205: db/02_auth_tables.sql and db/13_user_profile.sql,
migrated up and down.

Each test runs in a throwaway database on the DATABASE_URL server, so migrating down never
touches a developer's own data. Skipped when that user cannot create databases.
"""

import uuid

import pytest
from sqlalchemy import Connection, Engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.core.database import migrate_down, migrate_up
from tests.integration.helpers import add_restaurant, table_names

AUTH_TABLES = {"users", "restaurant_memberships", "invites", "eula_acceptances"}
PROFILE_COLUMNS = {"first_name", "last_name", "phone_number", "address"}


@pytest.fixture
def engine(scratch_engine: Engine) -> Engine:
    return scratch_engine


def add_user(connection: Connection, email: str) -> uuid.UUID:
    statement = text("INSERT INTO users (email, password_hash) VALUES (:email, 'x') RETURNING id")
    user_id: uuid.UUID = connection.execute(statement, {"email": email}).scalar_one()
    return user_id


def add_membership(
    connection: Connection, user_id: uuid.UUID, restaurant_id: uuid.UUID, role: str
) -> None:
    connection.execute(
        text(
            "INSERT INTO restaurant_memberships (user_id, restaurant_id, role) "
            "VALUES (:user_id, :restaurant_id, :role)"
        ),
        {"user_id": user_id, "restaurant_id": restaurant_id, "role": role},
    )


def test_migration_runs_up_and_down_cleanly(engine: Engine) -> None:
    migrate_up(engine)
    migrate_up(engine)  # running it twice changes nothing
    assert table_names(engine) >= AUTH_TABLES | {"restaurants"}

    migrate_down(engine)
    assert table_names(engine).isdisjoint(AUTH_TABLES)
    assert "restaurants" in table_names(engine)  # down only removes this issue's tables

    migrate_up(engine)
    assert table_names(engine) >= AUTH_TABLES


def user_columns(engine: Engine) -> set[str]:
    return {column["name"] for column in inspect(engine).get_columns("users")}


def test_user_profile_columns_are_added_and_removed(engine: Engine) -> None:
    migrate_up(engine)
    migrate_up(engine)  # db/13_user_profile.sql can run again
    assert user_columns(engine) >= PROFILE_COLUMNS

    migrate_down(engine)
    migrate_down(engine)  # nothing left to undo, still no error
    assert "users" not in table_names(engine)

    migrate_up(engine)
    assert user_columns(engine) >= PROFILE_COLUMNS


def test_profile_columns_are_optional(migrated: Connection) -> None:
    user_id = add_user(migrated, "john@example.com")
    profile = migrated.execute(
        text("SELECT first_name, last_name, phone_number, address FROM users WHERE id = :id"),
        {"id": user_id},
    ).one()
    assert tuple(profile) == (None, None, None, None)


def test_membership_role_defaults_to_owner(migrated: Connection) -> None:
    user_id = add_user(migrated, "john@example.com")
    restaurant_id = add_restaurant(migrated)
    migrated.execute(
        text(
            "INSERT INTO restaurant_memberships (user_id, restaurant_id) "
            "VALUES (:user_id, :restaurant_id)"
        ),
        {"user_id": user_id, "restaurant_id": restaurant_id},
    )
    role = migrated.execute(
        text("SELECT role FROM restaurant_memberships WHERE user_id = :id"), {"id": user_id}
    ).scalar_one()
    assert role == "owner"


def test_a_user_can_belong_to_several_restaurants(migrated: Connection) -> None:
    user_id = add_user(migrated, "john@example.com")
    add_membership(migrated, user_id, add_restaurant(migrated, "Mykonos Grill"), "owner")
    add_membership(migrated, user_id, add_restaurant(migrated, "Athens"), "kitchen_manager")
    memberships = migrated.execute(
        text("SELECT count(*) FROM restaurant_memberships WHERE user_id = :id"), {"id": user_id}
    ).scalar_one()
    assert memberships == 2


def test_email_is_unique(migrated: Connection) -> None:
    add_user(migrated, "john@example.com")
    with pytest.raises(IntegrityError, match="uq_users_email_lower"):
        add_user(migrated, "john@example.com")


@pytest.mark.parametrize("email", ["John@example.com", "john@example.com ", " john@example.com"])
def test_email_must_be_lowercase_without_spaces(migrated: Connection, email: str) -> None:
    with pytest.raises(IntegrityError, match="users_email_check"):
        add_user(migrated, email)


def test_membership_needs_an_existing_restaurant(migrated: Connection) -> None:
    user_id = add_user(migrated, "john@example.com")
    with pytest.raises(IntegrityError, match="restaurant_memberships_restaurant_id_fkey"):
        add_membership(migrated, user_id, uuid.uuid4(), "owner")


def test_role_must_be_owner_or_kitchen_manager(migrated: Connection) -> None:
    user_id = add_user(migrated, "john@example.com")
    restaurant_id = migrated.execute(
        text("INSERT INTO restaurants (name) VALUES ('Mykonos Grill') RETURNING id")
    ).scalar_one()
    with pytest.raises(IntegrityError, match="restaurant_memberships_role_check"):
        add_membership(migrated, user_id, restaurant_id, "admin")
