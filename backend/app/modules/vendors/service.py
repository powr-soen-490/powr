# Source-File AI Declaration
# AI contribution: 50% or more AI-generated

import csv
import io
import logging
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from uuid import UUID

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.vendors import repository
from app.modules.vendors.models import Vendor, VendorItem

logger = logging.getLogger(__name__)

_CUTOFF_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_MAX_PACK_SIZE = Decimal("9999999999.9999")  # NUMERIC(14, 4) max
_MAX_MONEY = Decimal("99999999.99")  # NUMERIC(10, 2) max
MAX_CSV_ROWS = 5000

_VALID_WEEKDAYS = frozenset(range(7))
_CSV_REQUIRED = {
    "ingredient_id",
    "pack_description",
    "pack_size_base_unit",
    "price_per_pack",
}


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


@dataclass(frozen=True)
class RejectedRow:
    row_number: int
    reason: str
    raw_data: dict[str, str]


@dataclass(frozen=True)
class CsvImportResult:
    imported_count: int
    rejected_rows: list[RejectedRow]


def _is_preferred_conflict(exc: IntegrityError) -> bool:
    orig = str(getattr(exc, "orig", exc))
    return "uq_preferred_vendor_per_ingredient" in orig


def _is_duplicate_item_conflict(exc: IntegrityError) -> bool:
    orig = str(getattr(exc, "orig", exc))
    return "uq_vendor_item_per_vendor_ingredient" in orig


def _validate_vendor_fields(
    name: str,
    delivery_weekdays: list[int],
    order_cutoff_time: str | None,
    order_minimum_amount: Decimal | None,
) -> None:
    if not name.strip():
        raise VendorValidationError("name must not be blank")
    if not delivery_weekdays:
        raise VendorValidationError("at least one delivery weekday is required")
    if any(d not in _VALID_WEEKDAYS for d in delivery_weekdays):
        raise VendorValidationError("delivery_weekdays must be integers 0-6")
    if order_cutoff_time is not None and not _CUTOFF_RE.match(order_cutoff_time):
        raise VendorValidationError("order_cutoff_time must be HH:MM (00:00-23:59)")
    if order_minimum_amount is not None:
        if not order_minimum_amount.is_finite() or order_minimum_amount < 0:
            raise VendorValidationError("order_minimum_amount must be finite and >= 0")
        if order_minimum_amount > _MAX_MONEY:
            raise VendorValidationError("order_minimum_amount exceeds maximum allowed value")


def _validate_item_fields(pack_size_base_unit: Decimal, price_per_pack: Decimal) -> None:
    if not pack_size_base_unit.is_finite() or pack_size_base_unit <= 0:
        raise VendorValidationError("pack_size_base_unit must be finite and > 0")
    if pack_size_base_unit > _MAX_PACK_SIZE:
        raise VendorValidationError("pack_size_base_unit exceeds maximum allowed value")
    if not price_per_pack.is_finite() or price_per_pack < 0:
        raise VendorValidationError("price_per_pack must be finite and >= 0")
    if price_per_pack > _MAX_MONEY:
        raise VendorValidationError("price_per_pack exceeds maximum allowed value")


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
    _validate_vendor_fields(name, delivery_weekdays, order_cutoff_time, order_minimum_amount)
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
    _validate_vendor_fields(name, delivery_weekdays, order_cutoff_time, order_minimum_amount)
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
    if repository.get_vendor(db, restaurant_id, vendor_id) is None:
        raise VendorNotFoundError(vendor_id)
    if not repository.ingredient_exists(db, restaurant_id, ingredient_id):
        raise VendorNotFoundError(ingredient_id)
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
        if _is_preferred_conflict(exc):
            raise VendorConflictError("preferred vendor already set for this ingredient") from exc
        if _is_duplicate_item_conflict(exc):
            raise VendorConflictError("vendor already has an item for this ingredient") from exc
        logger.exception("DB integrity error creating vendor item (vendor_id=%s)", vendor_id)
        raise VendorStorageError from exc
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
    except IntegrityError as exc:
        db.rollback()
        if _is_preferred_conflict(exc):
            raise VendorConflictError("concurrent preferred vendor update") from exc
        logger.exception(
            "DB integrity error setting preferred vendor item (item_id=%s, ingredient_id=%s)",
            item_id,
            ingredient_id,
        )
        raise VendorStorageError from exc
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


def _clean_csv_row(row: dict[str | None, str | list[str] | None]) -> tuple[dict[str, str], bool]:
    has_extra = None in row
    cleaned: dict[str, str] = {}
    for k, v in row.items():
        if k is None:
            continue
        cleaned[k.strip()] = v.strip() if isinstance(v, str) else ""
    return cleaned, has_extra


def _validate_csv_row(
    raw: dict[str, str],
    *,
    has_extra: bool,
    vendor_name: str,
    valid_ing_ids: set[UUID],
    seen_ingredients: set[UUID],
) -> tuple[dict[str, object] | None, str]:
    if has_extra:
        return None, "row has too many columns (check for unquoted commas)"
    row_vendor = raw.get("vendor_name", "")
    if row_vendor and row_vendor.lower() != vendor_name.strip().lower():
        return None, "vendor_name does not match target vendor"
    if not raw.get("pack_description"):
        return None, "pack_description is blank"
    size_err = _parse_positive_decimal(raw.get("pack_size_base_unit", ""), "pack_size_base_unit")
    if isinstance(size_err, str):
        return None, size_err
    price_err = _parse_nonneg_decimal(raw.get("price_per_pack", ""), "price_per_pack")
    if isinstance(price_err, str):
        return None, price_err
    try:
        ing_id = UUID(raw.get("ingredient_id", ""))
    except ValueError:
        return None, "ingredient_id is not a valid UUID"
    if ing_id not in valid_ing_ids:
        return None, "ingredient_id not found for this restaurant"
    if ing_id in seen_ingredients:
        return None, "duplicate ingredient_id in CSV"
    seen_ingredients.add(ing_id)
    is_pref = raw.get("is_preferred", "").lower() in ("1", "true", "yes")
    return {
        "ingredient_id": ing_id,
        "pack_description": raw["pack_description"],
        "pack_size_base_unit": size_err,
        "price_per_pack": price_err,
        "is_preferred": is_pref,
    }, ""


def _parse_positive_decimal(value: str, field: str) -> Decimal | str:
    try:
        num = Decimal(value)
    except InvalidOperation:
        return f"{field} is not a valid number"
    if not num.is_finite() or num <= 0:
        return f"{field} must be finite and > 0"
    if num > _MAX_PACK_SIZE:
        return f"{field} exceeds maximum allowed value"
    return num


def _parse_nonneg_decimal(value: str, field: str) -> Decimal | str:
    try:
        num = Decimal(value)
    except InvalidOperation:
        return f"{field} is not a valid number"
    if not num.is_finite() or num < 0:
        return f"{field} must be finite and >= 0"
    if num > _MAX_MONEY:
        return f"{field} exceeds maximum allowed value"
    return num


def import_vendor_items_csv(
    db: Session,
    restaurant_id: UUID,
    vendor_id: UUID,
    csv_content: str,
) -> CsvImportResult:
    """Parse CSV rows, validate each one, persist valid rows, return a per-row report."""
    vendor = repository.get_vendor(db, restaurant_id, vendor_id)
    if vendor is None:
        raise VendorNotFoundError(vendor_id)

    reader = csv.DictReader(io.StringIO(csv_content))
    if reader.fieldnames is None:
        return CsvImportResult(imported_count=0, rejected_rows=[])
    header_cols = {f.strip() for f in reader.fieldnames}
    missing = _CSV_REQUIRED - header_cols
    if missing:
        raise VendorValidationError(f"CSV missing required columns: {missing}")

    valid_ing_ids = repository.list_ingredient_ids(db, restaurant_id)
    valid_rows: list[dict[str, object]] = []
    rejected: list[RejectedRow] = []
    seen_ingredients: set[UUID] = set()

    for row_num, row in enumerate(reader, start=2):
        if row_num - 1 > MAX_CSV_ROWS:
            raise VendorValidationError(f"CSV exceeds maximum of {MAX_CSV_ROWS} rows")
        raw, has_extra = _clean_csv_row(row)
        parsed, reason = _validate_csv_row(
            raw,
            has_extra=has_extra,
            vendor_name=vendor.name,
            valid_ing_ids=valid_ing_ids,
            seen_ingredients=seen_ingredients,
        )
        if parsed is None:
            rejected.append(RejectedRow(row_number=row_num, reason=reason, raw_data=raw))
        else:
            parsed["vendor_id"] = vendor_id
            valid_rows.append(parsed)

    _persist_csv_rows(
        db,
        restaurant_id,
        vendor_id,
        valid_rows,
        overwrite_preferred="is_preferred" in header_cols,
    )
    logger.info(
        "CSV import complete (vendor_id=%s, restaurant_id=%s, imported=%d, rejected=%d)",
        vendor_id,
        restaurant_id,
        len(valid_rows),
        len(rejected),
    )
    return CsvImportResult(imported_count=len(valid_rows), rejected_rows=rejected)


def _persist_csv_rows(
    db: Session,
    restaurant_id: UUID,
    vendor_id: UUID,
    valid_rows: list[dict[str, object]],
    *,
    overwrite_preferred: bool = True,
) -> None:
    if not valid_rows:
        return
    try:
        repository.bulk_upsert_vendor_items(
            db, restaurant_id, valid_rows, overwrite_preferred=overwrite_preferred
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if _is_preferred_conflict(exc):
            raise VendorConflictError("preferred vendor conflict during CSV import") from exc
        logger.exception("DB integrity error during CSV import (vendor_id=%s)", vendor_id)
        raise VendorStorageError from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(
            "DB error during CSV import (vendor_id=%s, restaurant_id=%s)",
            vendor_id,
            restaurant_id,
        )
        raise VendorStorageError from exc
