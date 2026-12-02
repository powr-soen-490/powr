# Source-File AI Declaration
# AI contribution: 50% or more AI-generated

from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import CursorResult, text
from sqlalchemy.orm import Session

from app.modules.vendors.models import Vendor, VendorItem


def _changed_one_row(result: Any) -> bool:
    return isinstance(result, CursorResult) and result.rowcount == 1


def _vendor_from_row(row: Any) -> Vendor:
    raw_days = row.delivery_weekdays or []
    return Vendor(
        id=UUID(str(row.id)),
        restaurant_id=UUID(str(row.restaurant_id)),
        name=row.name,
        contact_email=row.contact_email,
        contact_phone=row.contact_phone,
        delivery_weekdays=tuple(int(d) for d in raw_days),
        order_cutoff_time=(
            row.order_cutoff_time.strftime("%H:%M") if row.order_cutoff_time else None
        ),
        order_minimum_amount=(
            Decimal(str(row.order_minimum_amount)) if row.order_minimum_amount is not None else None
        ),
        source=row.source,
        marketplace_vendor_id=(
            UUID(str(row.marketplace_vendor_id)) if row.marketplace_vendor_id else None
        ),
    )


def _vendor_item_from_row(row: Any) -> VendorItem:
    return VendorItem(
        id=UUID(str(row.id)),
        restaurant_id=UUID(str(row.restaurant_id)),
        vendor_id=UUID(str(row.vendor_id)),
        ingredient_id=UUID(str(row.ingredient_id)),
        pack_description=row.pack_description,
        pack_size_base_unit=Decimal(str(row.pack_size_base_unit)),
        price_per_pack=Decimal(str(row.price_per_pack)),
        is_preferred=bool(row.is_preferred),
        marketplace_product_id=(
            UUID(str(row.marketplace_product_id)) if row.marketplace_product_id else None
        ),
    )


_VENDOR_COLS = """
    id, restaurant_id, name, contact_email, contact_phone,
    delivery_weekdays, order_cutoff_time, order_minimum_amount, source, marketplace_vendor_id
"""

_ITEM_COLS = """
    id, restaurant_id, vendor_id, ingredient_id,
    pack_description, pack_size_base_unit, price_per_pack, is_preferred, marketplace_product_id
"""


def list_vendors(db: Session, restaurant_id: UUID) -> list[Vendor]:
    rows = (
        db.execute(
            text(f"SELECT {_VENDOR_COLS} FROM vendors WHERE restaurant_id = :r ORDER BY name"),
            {"r": restaurant_id},
        )
        .mappings()
        .all()
    )
    return [_vendor_from_row(r) for r in rows]


def get_vendor(db: Session, restaurant_id: UUID, vendor_id: UUID) -> Vendor | None:
    row = (
        db.execute(
            text(f"SELECT {_VENDOR_COLS} FROM vendors WHERE restaurant_id = :r AND id = :v"),
            {"r": restaurant_id, "v": vendor_id},
        )
        .mappings()
        .first()
    )
    return _vendor_from_row(row) if row is not None else None


def insert_vendor(
    db: Session,
    *,
    restaurant_id: UUID,
    name: str,
    contact_email: str | None,
    contact_phone: str | None,
    delivery_weekdays: list[int],
    order_cutoff_time: str | None,
    order_minimum_amount: Decimal | None,
    source: str = "manual",
) -> Vendor:
    row = (
        db.execute(
            text(f"""
                INSERT INTO vendors (
                    restaurant_id, name, contact_email, contact_phone,
                    delivery_weekdays, order_cutoff_time, order_minimum_amount, source
                )
                VALUES (
                    :restaurant_id, :name, :contact_email, :contact_phone,
                    :delivery_weekdays, :order_cutoff_time, :order_minimum_amount, :source
                )
                RETURNING {_VENDOR_COLS}
            """),
            {
                "restaurant_id": restaurant_id,
                "name": name,
                "contact_email": contact_email,
                "contact_phone": contact_phone,
                "delivery_weekdays": delivery_weekdays,
                "order_cutoff_time": order_cutoff_time,
                "order_minimum_amount": order_minimum_amount,
                "source": source,
            },
        )
        .mappings()
        .one()
    )
    return _vendor_from_row(row)


def update_vendor(
    db: Session,
    *,
    restaurant_id: UUID,
    vendor_id: UUID,
    name: str,
    contact_email: str | None,
    contact_phone: str | None,
    delivery_weekdays: list[int],
    order_cutoff_time: str | None,
    order_minimum_amount: Decimal | None,
) -> Vendor | None:
    row = (
        db.execute(
            text(f"""
                UPDATE vendors
                SET name                 = :name,
                    contact_email        = :contact_email,
                    contact_phone        = :contact_phone,
                    delivery_weekdays    = :delivery_weekdays,
                    order_cutoff_time    = :order_cutoff_time,
                    order_minimum_amount = :order_minimum_amount
                WHERE restaurant_id = :restaurant_id AND id = :vendor_id
                RETURNING {_VENDOR_COLS}
            """),
            {
                "restaurant_id": restaurant_id,
                "vendor_id": vendor_id,
                "name": name,
                "contact_email": contact_email,
                "contact_phone": contact_phone,
                "delivery_weekdays": delivery_weekdays,
                "order_cutoff_time": order_cutoff_time,
                "order_minimum_amount": order_minimum_amount,
            },
        )
        .mappings()
        .first()
    )
    return _vendor_from_row(row) if row is not None else None


def delete_vendor(db: Session, restaurant_id: UUID, vendor_id: UUID) -> bool:
    result = db.execute(
        text("DELETE FROM vendors WHERE restaurant_id = :r AND id = :v"),
        {"r": restaurant_id, "v": vendor_id},
    )
    return _changed_one_row(result)


def ingredient_exists(db: Session, restaurant_id: UUID, ingredient_id: UUID) -> bool:
    row = db.execute(
        text("SELECT 1 FROM ingredients WHERE restaurant_id = :r AND id = :i"),
        {"r": restaurant_id, "i": ingredient_id},
    ).first()
    return row is not None


def list_ingredient_ids(db: Session, restaurant_id: UUID) -> set[UUID]:
    rows = db.execute(
        text("SELECT id FROM ingredients WHERE restaurant_id = :r"),
        {"r": restaurant_id},
    ).scalars()
    return {UUID(str(row_id)) for row_id in rows}


def list_vendor_items(
    db: Session, restaurant_id: UUID, *, vendor_id: UUID | None = None
) -> list[VendorItem]:
    if vendor_id is not None:
        rows = (
            db.execute(
                text(
                    f"SELECT {_ITEM_COLS} FROM vendor_items"
                    " WHERE restaurant_id = :r AND vendor_id = :v"
                    " ORDER BY ingredient_id, id"
                ),
                {"r": restaurant_id, "v": vendor_id},
            )
            .mappings()
            .all()
        )
    else:
        rows = (
            db.execute(
                text(
                    f"SELECT {_ITEM_COLS} FROM vendor_items"
                    " WHERE restaurant_id = :r"
                    " ORDER BY ingredient_id, id"
                ),
                {"r": restaurant_id},
            )
            .mappings()
            .all()
        )
    return [_vendor_item_from_row(r) for r in rows]


def get_vendor_item(db: Session, restaurant_id: UUID, item_id: UUID) -> VendorItem | None:
    row = (
        db.execute(
            text(f"SELECT {_ITEM_COLS} FROM vendor_items WHERE restaurant_id = :r AND id = :i"),
            {"r": restaurant_id, "i": item_id},
        )
        .mappings()
        .first()
    )
    return _vendor_item_from_row(row) if row is not None else None


def insert_vendor_item(
    db: Session,
    *,
    restaurant_id: UUID,
    vendor_id: UUID,
    ingredient_id: UUID,
    pack_description: str,
    pack_size_base_unit: Decimal,
    price_per_pack: Decimal,
    is_preferred: bool,
) -> VendorItem:
    row = (
        db.execute(
            text(f"""
                INSERT INTO vendor_items (
                    restaurant_id, vendor_id, ingredient_id,
                    pack_description, pack_size_base_unit, price_per_pack, is_preferred
                )
                VALUES (
                    :restaurant_id, :vendor_id, :ingredient_id,
                    :pack_description, :pack_size_base_unit, :price_per_pack, :is_preferred
                )
                RETURNING {_ITEM_COLS}
            """),
            {
                "restaurant_id": restaurant_id,
                "vendor_id": vendor_id,
                "ingredient_id": ingredient_id,
                "pack_description": pack_description,
                "pack_size_base_unit": pack_size_base_unit,
                "price_per_pack": price_per_pack,
                "is_preferred": is_preferred,
            },
        )
        .mappings()
        .one()
    )
    return _vendor_item_from_row(row)


def update_vendor_item(
    db: Session,
    *,
    restaurant_id: UUID,
    item_id: UUID,
    pack_description: str,
    pack_size_base_unit: Decimal,
    price_per_pack: Decimal,
) -> VendorItem | None:
    row = (
        db.execute(
            text(f"""
                UPDATE vendor_items
                SET pack_description    = :pack_description,
                    pack_size_base_unit = :pack_size_base_unit,
                    price_per_pack      = :price_per_pack,
                    updated_at          = CURRENT_TIMESTAMP
                WHERE restaurant_id = :r AND id = :i
                RETURNING {_ITEM_COLS}
            """),
            {
                "r": restaurant_id,
                "i": item_id,
                "pack_description": pack_description,
                "pack_size_base_unit": pack_size_base_unit,
                "price_per_pack": price_per_pack,
            },
        )
        .mappings()
        .first()
    )
    return _vendor_item_from_row(row) if row is not None else None


def delete_vendor_item(db: Session, restaurant_id: UUID, item_id: UUID) -> bool:
    result = db.execute(
        text("DELETE FROM vendor_items WHERE restaurant_id = :r AND id = :i"),
        {"r": restaurant_id, "i": item_id},
    )
    return _changed_one_row(result)


def set_preferred_vendor_item(
    db: Session, restaurant_id: UUID, ingredient_id: UUID, item_id: UUID
) -> bool:
    # Lock all items for this ingredient so concurrent "set preferred" calls serialize
    # instead of racing on uq_preferred_vendor_per_ingredient.
    db.execute(
        text("""
            SELECT id FROM vendor_items
            WHERE restaurant_id = :r AND ingredient_id = :ing
            ORDER BY id
            FOR UPDATE
        """),
        {"r": restaurant_id, "ing": ingredient_id},
    ).all()
    db.execute(
        text("""
            UPDATE vendor_items
            SET is_preferred = FALSE, updated_at = CURRENT_TIMESTAMP
            WHERE restaurant_id = :r AND ingredient_id = :ing AND id != :i AND is_preferred = TRUE
        """),
        {"r": restaurant_id, "ing": ingredient_id, "i": item_id},
    )
    result = db.execute(
        text("""
            UPDATE vendor_items
            SET is_preferred = TRUE, updated_at = CURRENT_TIMESTAMP
            WHERE restaurant_id = :r AND ingredient_id = :ing AND id = :i
        """),
        {"r": restaurant_id, "ing": ingredient_id, "i": item_id},
    )
    return _changed_one_row(result)


def upsert_vendor_item(
    db: Session,
    *,
    restaurant_id: UUID,
    vendor_id: UUID,
    ingredient_id: UUID,
    pack_description: str,
    pack_size_base_unit: Decimal,
    price_per_pack: Decimal,
    is_preferred: bool,
    overwrite_preferred: bool = True,
) -> VendorItem:
    row = (
        db.execute(
            text(f"""
                INSERT INTO vendor_items (
                    restaurant_id, vendor_id, ingredient_id,
                    pack_description, pack_size_base_unit, price_per_pack, is_preferred
                )
                VALUES (
                    :restaurant_id, :vendor_id, :ingredient_id,
                    :pack_description, :pack_size_base_unit, :price_per_pack, :is_preferred
                )
                ON CONFLICT (restaurant_id, vendor_id, ingredient_id) DO UPDATE
                SET pack_description    = EXCLUDED.pack_description,
                    pack_size_base_unit = EXCLUDED.pack_size_base_unit,
                    price_per_pack      = EXCLUDED.price_per_pack,
                    is_preferred        = CASE
                        WHEN :overwrite_preferred THEN EXCLUDED.is_preferred
                        ELSE vendor_items.is_preferred
                    END,
                    updated_at          = CURRENT_TIMESTAMP
                RETURNING {_ITEM_COLS}
            """),
            {
                "restaurant_id": restaurant_id,
                "vendor_id": vendor_id,
                "ingredient_id": ingredient_id,
                "pack_description": pack_description,
                "pack_size_base_unit": pack_size_base_unit,
                "price_per_pack": price_per_pack,
                "is_preferred": is_preferred,
                "overwrite_preferred": overwrite_preferred,
            },
        )
        .mappings()
        .one()
    )
    return _vendor_item_from_row(row)


def _clear_preferred_for_ingredient(db: Session, restaurant_id: UUID, ingredient_id: UUID) -> None:
    db.execute(
        text("""
            SELECT id FROM vendor_items
            WHERE restaurant_id = :r AND ingredient_id = :ing
            ORDER BY id
            FOR UPDATE
        """),
        {"r": restaurant_id, "ing": ingredient_id},
    ).all()
    db.execute(
        text("""
            UPDATE vendor_items
            SET is_preferred = FALSE, updated_at = CURRENT_TIMESTAMP
            WHERE restaurant_id = :r AND ingredient_id = :ing AND is_preferred = TRUE
        """),
        {"r": restaurant_id, "ing": ingredient_id},
    )


def bulk_upsert_vendor_items(
    db: Session,
    restaurant_id: UUID,
    rows: list[dict[str, Any]],
    *,
    overwrite_preferred: bool = True,
) -> list[VendorItem]:
    if overwrite_preferred:
        for ing_id in sorted({r["ingredient_id"] for r in rows if r["is_preferred"]}):
            _clear_preferred_for_ingredient(db, restaurant_id, ing_id)
    return [
        upsert_vendor_item(
            db,
            restaurant_id=restaurant_id,
            vendor_id=r["vendor_id"],
            ingredient_id=r["ingredient_id"],
            pack_description=r["pack_description"],
            pack_size_base_unit=r["pack_size_base_unit"],
            price_per_pack=r["price_per_pack"],
            is_preferred=r["is_preferred"],
            overwrite_preferred=overwrite_preferred,
        )
        for r in rows
    ]
