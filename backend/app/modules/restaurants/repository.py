# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Database queries for restaurants and their members. Every query is scoped to one restaurant
or to the restaurants of one user, and archived restaurants are left out: none of their rows is
read or changed. The service commits or rolls back."""

from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

COLUMNS = (
    "id, name, address_line1, address_line2, city, region, postal_code, country, "
    "phone_number, time_zone, currency, onboarding_completed_at"
)
# The details update_details may change; the address has its own query.
DETAIL_COLUMNS = frozenset({"name", "phone_number", "time_zone", "currency"})
MEMBER_COLUMNS = "u.id AS user_id, u.email, u.first_name, u.last_name, rm.role"
OWNER = "owner"


def get_restaurant(db: Session, restaurant_id: UUID) -> dict[str, Any] | None:
    row = db.execute(
        text(
            f"SELECT {COLUMNS} FROM restaurants WHERE id = :restaurant_id AND archived_at IS NULL"
        ),
        {"restaurant_id": restaurant_id},
    ).first()
    return dict(row._mapping) if row else None


def insert_restaurant(db: Session, values: dict[str, str | None]) -> dict[str, Any]:
    row = db.execute(
        text(f"""
            INSERT INTO restaurants (name, phone_number, time_zone, currency)
            VALUES (:name, :phone_number, :time_zone, :currency)
            RETURNING {COLUMNS}
        """),
        values,
    ).one()
    return dict(row._mapping)


def insert_owner(db: Session, restaurant_id: UUID, user_id: UUID) -> None:
    db.execute(
        text("""
            INSERT INTO restaurant_memberships (restaurant_id, user_id, role)
            VALUES (:restaurant_id, :user_id, :role)
        """),
        {"restaurant_id": restaurant_id, "user_id": user_id, "role": OWNER},
    )


def list_owned_restaurants(db: Session, user_id: UUID) -> list[dict[str, Any]]:
    """The active restaurants the user owns, oldest first."""
    rows = db.execute(
        text(f"""
            SELECT {COLUMNS}
            FROM restaurants
            WHERE archived_at IS NULL
              AND id IN (
                  SELECT restaurant_id FROM restaurant_memberships
                  WHERE user_id = :user_id AND role = :role
              )
            ORDER BY created_at ASC, name ASC
        """),
        {"user_id": user_id, "role": OWNER},
    )
    return [dict(row._mapping) for row in rows]


def update_details(
    db: Session, restaurant_id: UUID, values: dict[str, str | None]
) -> dict[str, Any] | None:
    """Saves the given details (keys of DETAIL_COLUMNS). None if the restaurant does not exist or
    was archived."""
    unknown = set(values) - DETAIL_COLUMNS
    if unknown or not values:
        raise ValueError(f"Cannot update these restaurant columns: {sorted(unknown)}")
    # Column names come from DETAIL_COLUMNS only; the values are bound parameters.
    assignments = ", ".join(f"{column} = :{column}" for column in sorted(values))
    row = db.execute(
        text(f"""
            UPDATE restaurants
            SET {assignments}
            WHERE id = :restaurant_id AND archived_at IS NULL
            RETURNING {COLUMNS}
        """),
        {**values, "restaurant_id": restaurant_id},
    ).first()
    return dict(row._mapping) if row else None


def update_address(
    db: Session, restaurant_id: UUID, address: dict[str, str | None]
) -> dict[str, Any] | None:
    """Replaces the whole address. None if the restaurant does not exist or was archived."""
    row = db.execute(
        text(f"""
            UPDATE restaurants
            SET address_line1 = :address_line1,
                address_line2 = :address_line2,
                city = :city,
                region = :region,
                postal_code = :postal_code,
                country = :country
            WHERE id = :restaurant_id AND archived_at IS NULL
            RETURNING {COLUMNS}
        """),
        {**address, "restaurant_id": restaurant_id},
    ).first()
    return dict(row._mapping) if row else None


def archive_restaurant(db: Session, restaurant_id: UUID) -> bool:
    """Sets archived_at; nothing is deleted. False if the restaurant does not exist or was
    already archived."""
    row = db.execute(
        text("""
            UPDATE restaurants
            SET archived_at = NOW()
            WHERE id = :restaurant_id AND archived_at IS NULL
            RETURNING id
        """),
        {"restaurant_id": restaurant_id},
    ).first()
    return row is not None


def lock_restaurant(db: Session, restaurant_id: UUID) -> bool:
    """Locks the restaurant's row until the transaction ends, so membership changes in one
    restaurant run one at a time. False if it does not exist or was archived."""
    row = db.execute(
        text("""
            SELECT id FROM restaurants
            WHERE id = :restaurant_id AND archived_at IS NULL
            FOR UPDATE
        """),
        {"restaurant_id": restaurant_id},
    ).first()
    return row is not None


def list_members(db: Session, restaurant_id: UUID) -> list[dict[str, Any]]:
    """The restaurant's members, oldest membership first."""
    rows = db.execute(
        text(f"""
            SELECT {MEMBER_COLUMNS}
            FROM restaurant_memberships rm
            JOIN users u ON u.id = rm.user_id
            WHERE rm.restaurant_id = :restaurant_id
            ORDER BY rm.created_at ASC, u.email ASC
        """),
        {"restaurant_id": restaurant_id},
    )
    return [dict(row._mapping) for row in rows]


def get_member_role(db: Session, restaurant_id: UUID, user_id: UUID) -> str | None:
    role: str | None = db.execute(
        text("""
            SELECT role FROM restaurant_memberships
            WHERE restaurant_id = :restaurant_id AND user_id = :user_id
        """),
        {"restaurant_id": restaurant_id, "user_id": user_id},
    ).scalar_one_or_none()
    return role


def count_owners(db: Session, restaurant_id: UUID) -> int:
    owners: int = db.execute(
        text("""
            SELECT count(*) FROM restaurant_memberships
            WHERE restaurant_id = :restaurant_id AND role = :role
        """),
        {"restaurant_id": restaurant_id, "role": OWNER},
    ).scalar_one()
    return owners


def set_member_role(
    db: Session, restaurant_id: UUID, user_id: UUID, role: str
) -> dict[str, Any] | None:
    row = db.execute(
        text(f"""
            UPDATE restaurant_memberships rm
            SET role = :role
            FROM users u
            WHERE u.id = rm.user_id
              AND rm.restaurant_id = :restaurant_id
              AND rm.user_id = :user_id
            RETURNING {MEMBER_COLUMNS}
        """),
        {"restaurant_id": restaurant_id, "user_id": user_id, "role": role},
    ).first()
    return dict(row._mapping) if row else None


def delete_member(db: Session, restaurant_id: UUID, user_id: UUID) -> bool:
    row = db.execute(
        text("""
            DELETE FROM restaurant_memberships
            WHERE restaurant_id = :restaurant_id AND user_id = :user_id
            RETURNING id
        """),
        {"restaurant_id": restaurant_id, "user_id": user_id},
    ).first()
    return row is not None
