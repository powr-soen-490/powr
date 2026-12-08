# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Small database helpers used by several integration tests."""

import uuid
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, inspect, text
from sqlalchemy.orm import Session

TOAST = "TOAST"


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


def add_item(
    db: Session,
    restaurant_id: UUID,
    item_id: str,
    *,
    active: bool = True,
    mock: bool = False,
    price: Decimal | None = None,
) -> None:
    db.execute(
        text("""
            INSERT INTO menu_items (
                restaurant_id, provider, pos_item_id, name, price, currency, is_active, is_mock
            ) VALUES (
                :restaurant_id, :provider, :item_id, :item_id, :price, 'USD', :active, :mock
            )
        """),
        {
            "restaurant_id": restaurant_id,
            "provider": TOAST,
            "item_id": item_id,
            "active": active,
            "mock": mock,
            "price": price,
        },
    )


def add_import_coverage(
    db: Session, restaurant_id: UUID, start_date: date, last_completed_date: date
) -> None:
    db.execute(
        text("""
            INSERT INTO sync_jobs (
                restaurant_id, provider, status, start_date, end_date, last_completed_date
            ) VALUES (:restaurant_id, :provider, 'failed', :start_date, :end_date, :last_day)
        """),
        {
            "restaurant_id": restaurant_id,
            "provider": TOAST,
            "start_date": start_date,
            "end_date": last_completed_date,
            "last_day": last_completed_date,
        },
    )


def add_sale(
    db: Session,
    restaurant_id: UUID,
    item_id: str,
    business_date: date,
    quantity: Decimal,
    *,
    voided: bool = False,
    mock: bool = False,
) -> None:
    order_id = uuid4()
    db.execute(
        text("""
            INSERT INTO sales_orders (
                id, restaurant_id, provider, pos_order_id, business_date, opened_at, is_mock
            ) VALUES (
                :id, :restaurant_id, :provider, :pos_order_id, :business_date, now(), :mock
            )
        """),
        {
            "id": order_id,
            "restaurant_id": restaurant_id,
            "provider": TOAST,
            "pos_order_id": str(order_id),
            "business_date": business_date,
            "mock": mock,
        },
    )
    db.execute(
        text("""
            INSERT INTO sales_order_lines (
                restaurant_id, sales_order_id, pos_line_id, pos_item_id, item_name,
                quantity, business_date, is_voided
            ) VALUES (
                :restaurant_id, :order_id, :line_id, :item_id, :item_id,
                :quantity, :business_date, :voided
            )
        """),
        {
            "restaurant_id": restaurant_id,
            "order_id": order_id,
            "line_id": str(uuid4()),
            "item_id": item_id,
            "quantity": quantity,
            "business_date": business_date,
            "voided": voided,
        },
    )
