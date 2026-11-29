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
