# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Database queries for copying a marketplace vendor into a restaurant's vendors (#186).

Kept apart from repository.py so that file stays under the 500-line limit. Every query is
scoped to one restaurant. Nothing here commits: copy_service.py owns the transaction.
"""

from decimal import Decimal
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
