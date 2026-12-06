# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Small database helpers used by several integration tests."""

import uuid

from sqlalchemy import Connection, Engine, inspect, text
from sqlalchemy.orm import Session


def table_names(engine: Engine) -> set[str]:
    return set(inspect(engine).get_table_names())


def add_restaurant(db: Connection | Session, name: str = "Mykonos Grill") -> uuid.UUID:
    """Insert a restaurant and return its id. The caller commits."""
    statement = text("INSERT INTO restaurants (name) VALUES (:name) RETURNING id")
    restaurant_id: uuid.UUID = db.execute(statement, {"name": name}).scalar_one()
    return restaurant_id


def add_membership(
    db: Connection | Session,
    restaurant_id: uuid.UUID | str,
    user_id: uuid.UUID | str,
    role: str | None = None,
) -> None:
    """Make the user a member of the restaurant; without a role, the column default (owner)
    applies. The caller commits."""
    if role is None:
        statement = text(
            "INSERT INTO restaurant_memberships (restaurant_id, user_id) "
            "VALUES (:restaurant_id, :user_id)"
        )
    else:
        statement = text(
            "INSERT INTO restaurant_memberships (restaurant_id, user_id, role) "
            "VALUES (:restaurant_id, :user_id, :role)"
        )
    db.execute(statement, {"restaurant_id": restaurant_id, "user_id": user_id, "role": role})


def add_toast_connection(
    db: Connection | Session, restaurant_id: uuid.UUID | str, client_id: str = "client"
) -> None:
    """Connect the restaurant to Toast location "guid". The secret is a placeholder, so only
    tests that never decrypt it (their Toast adapter is a fake) can use this. The caller
    commits."""
    db.execute(
        text(
            "INSERT INTO pos_connections "
            "(restaurant_id, provider, location_id, client_id, client_secret) "
            "VALUES (:restaurant_id, 'TOAST', 'guid', :client_id, 'not-decrypted-in-tests')"
        ),
        {"restaurant_id": restaurant_id, "client_id": client_id},
    )
