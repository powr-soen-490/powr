# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Database queries for the restaurant's own details. Every query is scoped to one restaurant."""

from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

COLUMNS = "id, name, address_line1, address_line2, city, region, postal_code, country"


def get_restaurant(db: Session, restaurant_id: UUID) -> dict[str, Any] | None:
    row = db.execute(
        text(f"SELECT {COLUMNS} FROM restaurants WHERE id = :restaurant_id"),
        {"restaurant_id": restaurant_id},
    ).first()
    return dict(row._mapping) if row else None


def update_address(
    db: Session, restaurant_id: UUID, address: dict[str, str | None]
) -> dict[str, Any] | None:
    """Replaces the whole address. None if the restaurant does not exist. The caller commits."""
    row = db.execute(
        text(f"""
            UPDATE restaurants
            SET address_line1 = :address_line1,
                address_line2 = :address_line2,
                city = :city,
                region = :region,
                postal_code = :postal_code,
                country = :country
            WHERE id = :restaurant_id
            RETURNING {COLUMNS}
        """),
        {**address, "restaurant_id": restaurant_id},
    ).first()
    return dict(row._mapping) if row else None
