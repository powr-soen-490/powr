# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Database queries for vendors copied from the marketplace (#186): making the copy, and
keeping copied items in step with marketplace prices.

Kept apart from repository.py so that file stays under the 500-line limit. Every query is
scoped to one restaurant. Nothing here commits: copy_service.py owns the transaction.
"""

from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


def find_copy(db: Session, restaurant_id: UUID, marketplace_vendor_id: UUID) -> UUID | None:
    """The restaurant's own copy of a marketplace vendor, locked until the transaction ends so
    two adds of the same vendor at once cannot both create it."""
    found: UUID | None = db.execute(
        text("""
            SELECT id FROM vendors
            WHERE restaurant_id = :r AND marketplace_vendor_id = :m
            FOR UPDATE
        """),
        {"r": restaurant_id, "m": marketplace_vendor_id},
    ).scalar_one_or_none()
    return found


def insert_copy(
    db: Session,
    *,
    restaurant_id: UUID,
    marketplace_vendor_id: UUID,
    name: str,
    contact_email: str | None,
    contact_phone: str | None,
    delivery_weekdays: list[int],
    order_minimum_amount: Decimal | None,
) -> UUID:
    """A new vendor with source 'marketplace'. The order cutoff is left empty: it is agreed
    between the vendor and each restaurant, so the marketplace never knows it."""
    new_id: UUID = db.execute(
        text("""
            INSERT INTO vendors (
                restaurant_id, name, contact_email, contact_phone, delivery_weekdays,
                order_minimum_amount, source, marketplace_vendor_id
            )
            VALUES (
                :restaurant_id, :name, :contact_email, :contact_phone, :delivery_weekdays,
                :order_minimum_amount, 'marketplace', :marketplace_vendor_id
            )
            RETURNING id
        """),
        {
            "restaurant_id": restaurant_id,
            "name": name,
            "contact_email": contact_email,
            "contact_phone": contact_phone,
            "delivery_weekdays": delivery_weekdays,
            "order_minimum_amount": order_minimum_amount,
            "marketplace_vendor_id": marketplace_vendor_id,
        },
    ).scalar_one()
    return new_id


def item_links(db: Session, restaurant_id: UUID, vendor_id: UUID) -> list[tuple[UUID, UUID | None]]:
    """(ingredient_id, marketplace_product_id) of every item the vendor already has."""
    rows = db.execute(
        text("""
            SELECT ingredient_id, marketplace_product_id FROM vendor_items
            WHERE restaurant_id = :r AND vendor_id = :v
        """),
        {"r": restaurant_id, "v": vendor_id},
    ).all()
    return [(row.ingredient_id, row.marketplace_product_id) for row in rows]


def has_preferred_vendor(db: Session, restaurant_id: UUID, ingredient_id: UUID) -> bool:
    row = db.execute(
        text("""
            SELECT 1 FROM vendor_items
            WHERE restaurant_id = :r AND ingredient_id = :i AND is_preferred
        """),
        {"r": restaurant_id, "i": ingredient_id},
    ).first()
    return row is not None


def insert_copied_item(
    db: Session,
    *,
    restaurant_id: UUID,
    vendor_id: UUID,
    ingredient_id: UUID,
    marketplace_product_id: UUID,
    pack_description: str,
    pack_size_base_unit: Decimal,
    price_per_pack: Decimal,
    is_preferred: bool,
) -> UUID:
    """The marketplace price is also kept as marketplace_price_seen, so a later change of the
    marketplace price can be noticed without nagging about a price the restaurant set."""
    new_id: UUID = db.execute(
        text("""
            INSERT INTO vendor_items (
                restaurant_id, vendor_id, ingredient_id, pack_description,
                pack_size_base_unit, price_per_pack, is_preferred,
                marketplace_product_id, marketplace_price_seen
            )
            VALUES (
                :restaurant_id, :vendor_id, :ingredient_id, :pack_description,
                :pack_size_base_unit, :price_per_pack, :is_preferred,
                :marketplace_product_id, :price_per_pack
            )
            RETURNING id
        """),
        {
            "restaurant_id": restaurant_id,
            "vendor_id": vendor_id,
            "ingredient_id": ingredient_id,
            "pack_description": pack_description,
            "pack_size_base_unit": pack_size_base_unit,
            "price_per_pack": price_per_pack,
            "is_preferred": is_preferred,
            "marketplace_product_id": marketplace_product_id,
        },
    ).scalar_one()
    return new_id


def list_linked_items(
    db: Session, restaurant_id: UUID, *, vendor_id: UUID | None
) -> list[dict[str, Any]]:
    """The restaurant's items copied from a marketplace product, with their vendor's name."""
    rows = db.execute(
        text("""
            SELECT vi.id, vi.vendor_id, v.name AS vendor_name, vi.marketplace_product_id,
                   vi.pack_description, vi.pack_size_base_unit, vi.price_per_pack,
                   vi.marketplace_price_seen
            FROM vendor_items vi
            JOIN vendors v ON v.id = vi.vendor_id AND v.restaurant_id = vi.restaurant_id
            WHERE vi.restaurant_id = :r
              AND vi.marketplace_product_id IS NOT NULL
              AND (CAST(:vendor_id AS UUID) IS NULL OR vi.vendor_id = :vendor_id)
            ORDER BY v.name, vi.pack_description
        """),
        {"r": restaurant_id, "vendor_id": vendor_id},
    ).mappings()
    return [dict(row) for row in rows]


def take_marketplace_price(
    db: Session,
    restaurant_id: UUID,
    item_id: UUID,
    *,
    pack_description: str,
    pack_size_base_unit: Decimal,
    price_per_pack: Decimal,
) -> None:
    """The item takes the marketplace pack and price, and that price becomes the one seen."""
    db.execute(
        text("""
            UPDATE vendor_items
            SET pack_description = :pack_description,
                pack_size_base_unit = :pack_size_base_unit,
                price_per_pack = :price_per_pack,
                marketplace_price_seen = :price_per_pack,
                updated_at = now()
            WHERE restaurant_id = :r AND id = :id
        """),
        {
            "r": restaurant_id,
            "id": item_id,
            "pack_description": pack_description,
            "pack_size_base_unit": pack_size_base_unit,
            "price_per_pack": price_per_pack,
        },
    )


def mark_price_seen(db: Session, restaurant_id: UUID, item_id: UUID, price: Decimal) -> None:
    """Remembers the marketplace price without changing the restaurant's own price."""
    db.execute(
        text("""
            UPDATE vendor_items SET marketplace_price_seen = :price, updated_at = now()
            WHERE restaurant_id = :r AND id = :id
        """),
        {"r": restaurant_id, "id": item_id, "price": price},
    )
