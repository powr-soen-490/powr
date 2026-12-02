# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Vendors copied from the marketplace (#186): copying a marketplace vendor and some of its
products into a restaurant's vendors, then keeping the copied prices in step.

The marketplace module checks what may be copied (area, products, ingredient kinds) and calls
copy_from_marketplace. Everything is saved in one transaction: either the whole copy is
saved, or nothing is.

Rules:
* A restaurant has at most one copy of each marketplace vendor. Adding the vendor again adds
  the new products to that copy.
* A product that is already in the copy is skipped, so pressing Add twice changes nothing.
* A copied item becomes the preferred vendor for its ingredient only when the ingredient has
  none yet, so an existing choice is never changed behind the restaurant's back.
* A copied item remembers the marketplace price and pack it last saw. When either changes,
  the restaurant either takes them (Update) or keeps its own (Dismiss); both make the new
  marketplace price and pack the ones seen. Its own price is never changed by itself.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.vendors import copy_repository, repository
from app.modules.vendors.models import Vendor, VendorItem
from app.modules.vendors.service import VendorConflictError, VendorError, VendorStorageError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CopiedItem:
    marketplace_product_id: UUID
    ingredient_id: UUID
    ingredient_name: str  # only for messages
    pack_description: str
    pack_size_base_unit: Decimal
    price_per_pack: Decimal


@dataclass(frozen=True)
class MarketplaceCopy:
    marketplace_vendor_id: UUID
    name: str
    contact_email: str | None
    contact_phone: str | None
    delivery_weekdays: tuple[int, ...]
    order_minimum_amount: Decimal | None
    items: tuple[CopiedItem, ...]


@dataclass(frozen=True)
class CopyResult:
    vendor: Vendor
    created_vendor: bool  # False when the products were added to an existing copy
    added_items: tuple[VendorItem, ...]
    # Products that were already in the copy, so nothing was added for them
    already_added_product_ids: tuple[UUID, ...]


def _copy_items(
    db: Session, restaurant_id: UUID, vendor: Vendor, items: tuple[CopiedItem, ...]
) -> tuple[list[UUID], list[UUID]]:
    """Inserts the items the copy does not have yet. Returns (new item ids, skipped ids)."""
    links = copy_repository.item_links(db, restaurant_id, vendor.id)
    copied_products = {product_id for _, product_id in links if product_id is not None}
    ingredients_with_item = {ingredient_id for ingredient_id, _ in links}
    added: list[UUID] = []
    skipped: list[UUID] = []
    for item in items:
        if item.marketplace_product_id in copied_products:
            skipped.append(item.marketplace_product_id)
            continue
        if item.ingredient_id in ingredients_with_item:
            raise VendorConflictError(
                f"{vendor.name} already has a product for {item.ingredient_name}."
            )
        preferred = not copy_repository.has_preferred_vendor(db, restaurant_id, item.ingredient_id)
        added.append(
            copy_repository.insert_copied_item(
                db,
                restaurant_id=restaurant_id,
                vendor_id=vendor.id,
                ingredient_id=item.ingredient_id,
                marketplace_product_id=item.marketplace_product_id,
                pack_description=item.pack_description,
                pack_size_base_unit=item.pack_size_base_unit,
                price_per_pack=item.price_per_pack,
                is_preferred=preferred,
            )
        )
    return added, skipped


def _get_or_create_copy(
    db: Session, restaurant_id: UUID, copy: MarketplaceCopy
) -> tuple[Vendor, bool]:
    vendor_id = copy_repository.find_copy(db, restaurant_id, copy.marketplace_vendor_id)
    created = vendor_id is None
    if vendor_id is None:
        vendor_id = copy_repository.insert_copy(
            db,
            restaurant_id=restaurant_id,
            marketplace_vendor_id=copy.marketplace_vendor_id,
            name=copy.name,
            contact_email=copy.contact_email,
            contact_phone=copy.contact_phone,
            delivery_weekdays=list(copy.delivery_weekdays),
            order_minimum_amount=copy.order_minimum_amount,
        )
    vendor = repository.get_vendor(db, restaurant_id, vendor_id)
    if vendor is None:  # cannot happen inside the transaction; keeps the types honest
        raise VendorStorageError
    return vendor, created


def copy_from_marketplace(db: Session, restaurant_id: UUID, copy: MarketplaceCopy) -> CopyResult:
    try:
        vendor, created = _get_or_create_copy(db, restaurant_id, copy)
        added_ids, skipped = _copy_items(db, restaurant_id, vendor, copy.items)
        added = [repository.get_vendor_item(db, restaurant_id, item_id) for item_id in added_ids]
        db.commit()
    except VendorError:
        db.rollback()
        raise
    except IntegrityError as exc:
        # Someone added the same vendor or product at the same moment
        db.rollback()
        logger.warning("Marketplace copy conflicted (restaurant_id=%s)", restaurant_id)
        raise VendorConflictError("This vendor was just changed. Try again.") from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("DB error copying a marketplace vendor (restaurant_id=%s)", restaurant_id)
        raise VendorStorageError from exc

    logger.info(
        "Marketplace vendor copied (vendor_id=%s, restaurant_id=%s, created=%s, items=%s)",
        vendor.id,
        restaurant_id,
        created,
        len(added),
    )
    return CopyResult(
        vendor=vendor,
        created_vendor=created,
        added_items=tuple(item for item in added if item is not None),
        already_added_product_ids=tuple(skipped),
    )


@dataclass(frozen=True)
class LinkedItem:
    """One of the restaurant's items that was copied from a marketplace product."""

    id: UUID
    vendor_id: UUID
    vendor_name: str
    ingredient_id: UUID
    marketplace_product_id: UUID
    pack_description: str
    pack_size_base_unit: Decimal
    price_per_pack: Decimal  # the restaurant's own price
    # The marketplace price and pack (base unit) when last copied or reviewed
    marketplace_price_seen: Decimal | None
    marketplace_pack_seen: Decimal | None


@dataclass(frozen=True)
class MarketplacePrice:
    """The marketplace's current pack and price for one linked item."""

    item_id: UUID
    pack_description: str
    pack_size_base_unit: Decimal
    price_per_pack: Decimal


def list_linked_items(
    db: Session, restaurant_id: UUID, *, vendor_id: UUID | None = None
) -> list[LinkedItem]:
    try:
        rows = copy_repository.list_linked_items(db, restaurant_id, vendor_id=vendor_id)
    except SQLAlchemyError as exc:
        logger.exception("DB error listing marketplace items (restaurant_id=%s)", restaurant_id)
        raise VendorStorageError from exc
    return [LinkedItem(**row) for row in rows]


def _save(db: Session, restaurant_id: UUID, action: str, save: Callable[[], None]) -> None:
    try:
        save()
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("DB error: %s (restaurant_id=%s)", action, restaurant_id)
        raise VendorStorageError from exc


def take_marketplace_prices(
    db: Session, restaurant_id: UUID, prices: list[MarketplacePrice]
) -> None:
    """Each item takes the marketplace pack and price (Update), in one transaction."""

    def save() -> None:
        for price in prices:
            copy_repository.take_marketplace_price(
                db,
                restaurant_id,
                price.item_id,
                pack_description=price.pack_description,
                pack_size_base_unit=price.pack_size_base_unit,
                price_per_pack=price.price_per_pack,
            )

    _save(db, restaurant_id, "taking marketplace prices", save)
    logger.info("Marketplace prices taken (restaurant_id=%s, items=%s)", restaurant_id, len(prices))


def keep_own_prices(db: Session, restaurant_id: UUID, prices: list[MarketplacePrice]) -> None:
    """Each item keeps its own price, and the marketplace price is remembered as seen
    (Dismiss), so the same change is not shown again."""

    def save() -> None:
        for price in prices:
            copy_repository.mark_price_seen(
                db,
                restaurant_id,
                price.item_id,
                price=price.price_per_pack,
                pack_size=price.pack_size_base_unit,
            )

    _save(db, restaurant_id, "dismissing marketplace prices", save)
    logger.info(
        "Marketplace price changes dismissed (restaurant_id=%s, items=%s)",
        restaurant_id,
        len(prices),
    )
