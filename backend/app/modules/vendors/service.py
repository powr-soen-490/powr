# Source-File AI Declaration
# AI contribution: 50% or more AI-generated

import csv
import io
import logging
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from uuid import UUID

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.vendors import repository
from app.modules.vendors.models import Vendor, VendorItem

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class VendorError(Exception):
    pass


class VendorNotFoundError(VendorError):
    pass


class VendorItemNotFoundError(VendorError):
    pass


class VendorValidationError(VendorError):
    pass


class VendorConflictError(VendorError):
    pass


class VendorStorageError(VendorError):
    pass


# ---------------------------------------------------------------------------
# CSV import result
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RejectedRow:
    row_number: int
    reason: str
    raw_data: dict[str, str]


@dataclass(frozen=True)
class CsvImportResult:
    imported_count: int
    rejected_rows: list[RejectedRow]


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

_VALID_WEEKDAYS = frozenset(range(7))
_CSV_REQUIRED = {
    "vendor_name",
    "ingredient_id",
    "pack_description",
    "pack_size_base_unit",
    "price_per_pack",
}


def _validate_vendor_fields(
    name: str,
    delivery_weekdays: list[int],
    order_minimum_amount: Decimal | None,
) -> None:
    if not name.strip():
        raise VendorValidationError("name must not be blank")
    if not delivery_weekdays:
        raise VendorValidationError("at least one delivery weekday is required")
    if any(d not in _VALID_WEEKDAYS for d in delivery_weekdays):
        raise VendorValidationError("delivery_weekdays must be integers 0-6")
    if order_minimum_amount is not None and order_minimum_amount < 0:
        raise VendorValidationError("order_minimum_amount must be >= 0")


def _validate_item_fields(
    pack_size_base_unit: Decimal,
    price_per_pack: Decimal,
) -> None:
    if pack_size_base_unit <= 0:
        raise VendorValidationError("pack_size_base_unit must be > 0")
    if price_per_pack < 0:
        raise VendorValidationError("price_per_pack must be >= 0")


# ---------------------------------------------------------------------------
# Vendor CRUD
# ---------------------------------------------------------------------------


def list_vendors(db: Session, restaurant_id: UUID) -> list[Vendor]:
    return repository.list_vendors(db, restaurant_id)


def get_vendor(db: Session, restaurant_id: UUID, vendor_id: UUID) -> Vendor:
    vendor = repository.get_vendor(db, restaurant_id, vendor_id)
    if vendor is None:
        raise VendorNotFoundError(vendor_id)
    return vendor


def create_vendor(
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
    _validate_vendor_fields(name, delivery_weekdays, order_minimum_amount)
    try:
        vendor = repository.insert_vendor(
            db,
            restaurant_id=restaurant_id,
            name=name,
            contact_email=contact_email,
            contact_phone=contact_phone,
            delivery_weekdays=delivery_weekdays,
            order_cutoff_time=order_cutoff_time,
            order_minimum_amount=order_minimum_amount,
            source=source,
        )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("DB error creating vendor (restaurant_id=%s)", restaurant_id)
        raise VendorStorageError from exc
    logger.info("vendor created (vendor_id=%s, restaurant_id=%s)", vendor.id, restaurant_id)
    return vendor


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
) -> Vendor:
    _validate_vendor_fields(name, delivery_weekdays, order_minimum_amount)
    try:
        vendor = repository.update_vendor(
            db,
            restaurant_id=restaurant_id,
            vendor_id=vendor_id,
            name=name,
            contact_email=contact_email,
            contact_phone=contact_phone,
            delivery_weekdays=delivery_weekdays,
            order_cutoff_time=order_cutoff_time,
            order_minimum_amount=order_minimum_amount,
        )
        if vendor is None:
            raise VendorNotFoundError(vendor_id)
        db.commit()
    except VendorError:
        db.rollback()
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("DB error updating vendor (vendor_id=%s)", vendor_id)
        raise VendorStorageError from exc
    logger.info("vendor updated (vendor_id=%s, restaurant_id=%s)", vendor_id, restaurant_id)
    return vendor


def delete_vendor(db: Session, restaurant_id: UUID, vendor_id: UUID) -> None:
    try:
        removed = repository.delete_vendor(db, restaurant_id, vendor_id)
        if not removed:
            raise VendorNotFoundError(vendor_id)
        db.commit()
    except VendorError:
        db.rollback()
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("DB error deleting vendor (vendor_id=%s)", vendor_id)
        raise VendorStorageError from exc
    logger.info("vendor deleted (vendor_id=%s, restaurant_id=%s)", vendor_id, restaurant_id)


# ---------------------------------------------------------------------------
# Vendor item CRUD
# ---------------------------------------------------------------------------


def list_vendor_items(
    db: Session, restaurant_id: UUID, *, vendor_id: UUID | None = None
) -> list[VendorItem]:
    return repository.list_vendor_items(db, restaurant_id, vendor_id=vendor_id)


def get_vendor_item(db: Session, restaurant_id: UUID, item_id: UUID) -> VendorItem:
    item = repository.get_vendor_item(db, restaurant_id, item_id)
    if item is None:
        raise VendorItemNotFoundError(item_id)
    return item


def create_vendor_item(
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
    _validate_item_fields(pack_size_base_unit, price_per_pack)
    try:
        item = repository.insert_vendor_item(
            db,
            restaurant_id=restaurant_id,
            vendor_id=vendor_id,
            ingredient_id=ingredient_id,
            pack_description=pack_description,
            pack_size_base_unit=pack_size_base_unit,
            price_per_pack=price_per_pack,
            is_preferred=is_preferred,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise VendorConflictError("preferred vendor already set for this ingredient") from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("DB error creating vendor item (vendor_id=%s)", vendor_id)
        raise VendorStorageError from exc
    return item


def update_vendor_item(
    db: Session,
    *,
    restaurant_id: UUID,
    item_id: UUID,
    pack_description: str,
    pack_size_base_unit: Decimal,
    price_per_pack: Decimal,
) -> VendorItem:
    _validate_item_fields(pack_size_base_unit, price_per_pack)
    try:
        item = repository.update_vendor_item(
            db,
            restaurant_id=restaurant_id,
            item_id=item_id,
            pack_description=pack_description,
            pack_size_base_unit=pack_size_base_unit,
            price_per_pack=price_per_pack,
        )
        if item is None:
            raise VendorItemNotFoundError(item_id)
        db.commit()
    except VendorError:
        db.rollback()
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("DB error updating vendor item (item_id=%s)", item_id)
        raise VendorStorageError from exc
    return item


def delete_vendor_item(db: Session, restaurant_id: UUID, item_id: UUID) -> None:
    try:
        removed = repository.delete_vendor_item(db, restaurant_id, item_id)
        if not removed:
            raise VendorItemNotFoundError(item_id)
        db.commit()
    except VendorError:
        db.rollback()
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("DB error deleting vendor item (item_id=%s)", item_id)
        raise VendorStorageError from exc


def set_preferred_vendor_item(
    db: Session, restaurant_id: UUID, ingredient_id: UUID, item_id: UUID
) -> None:
    try:
        updated = repository.set_preferred_vendor_item(db, restaurant_id, ingredient_id, item_id)
        if not updated:
            raise VendorItemNotFoundError(item_id)
        db.commit()
    except VendorError:
        db.rollback()
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(
            "DB error setting preferred vendor item (item_id=%s, ingredient_id=%s)",
            item_id,
            ingredient_id,
        )
        raise VendorStorageError from exc
    logger.info(
        "preferred vendor set (item_id=%s, ingredient_id=%s, restaurant_id=%s)",
        item_id,
        ingredient_id,
        restaurant_id,
    )


# ---------------------------------------------------------------------------
# CSV import
# ---------------------------------------------------------------------------


def import_vendor_items_csv(
    db: Session,
    restaurant_id: UUID,
    vendor_id: UUID,
    csv_content: str,
) -> CsvImportResult:
    """Parse CSV rows, validate each one, persist valid rows, return a per-row report."""
    reader = csv.DictReader(io.StringIO(csv_content))
    if reader.fieldnames is None:
        return CsvImportResult(imported_count=0, rejected_rows=[])

    missing = _CSV_REQUIRED - {f.strip() for f in reader.fieldnames}
    if missing:
        raise VendorValidationError(f"CSV missing required columns: {missing}")

    valid_rows: list[dict[str, object]] = []
    rejected: list[RejectedRow] = []

    for row_num, row in enumerate(reader, start=2):  # row 1 is the header
        raw = {k: (v or "").strip() for k, v in row.items()}
        reason = _validate_csv_row(raw)
        if reason:
            rejected.append(RejectedRow(row_number=row_num, reason=reason, raw_data=raw))
            continue
        try:
            ing_id = UUID(raw["ingredient_id"])
        except ValueError:
            rejected.append(
                RejectedRow(
                    row_number=row_num,
                    reason="ingredient_id is not a valid UUID",
                    raw_data=raw,
                )
            )
            continue
        valid_rows.append(
            {
                "vendor_id": vendor_id,
                "ingredient_id": ing_id,
                "pack_description": raw["pack_description"],
                "pack_size_base_unit": Decimal(raw["pack_size_base_unit"]),
                "price_per_pack": Decimal(raw["price_per_pack"]),
                "is_preferred": raw.get("is_preferred", "").lower() in ("1", "true", "yes"),
            }
        )

    if valid_rows:
        try:
            repository.bulk_insert_vendor_items(db, restaurant_id, valid_rows)
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise VendorConflictError("preferred vendor conflict during CSV import") from exc
        except SQLAlchemyError as exc:
            db.rollback()
            logger.exception(
                "DB error during CSV import (vendor_id=%s, restaurant_id=%s)",
                vendor_id,
                restaurant_id,
            )
            raise VendorStorageError from exc

    logger.info(
        "CSV import complete (vendor_id=%s, restaurant_id=%s, imported=%d, rejected=%d)",
        vendor_id,
        restaurant_id,
        len(valid_rows),
        len(rejected),
    )
    return CsvImportResult(imported_count=len(valid_rows), rejected_rows=rejected)


def _validate_csv_row(row: dict[str, str]) -> str:
    """Return an error message if the row is invalid, else empty string."""
    if not row.get("pack_description"):
        return "pack_description is blank"
    try:
        size = Decimal(row["pack_size_base_unit"])
    except InvalidOperation:
        return "pack_size_base_unit is not a valid number"
    if size <= 0:
        return "pack_size_base_unit must be > 0"
    try:
        price = Decimal(row["price_per_pack"])
    except InvalidOperation:
        return "price_per_pack is not a valid number"
    if price < 0:
        return "price_per_pack must be >= 0"
    return ""
