# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Marketplace price changes (issue #186).

When an item was copied from the marketplace, the marketplace price and pack size at that
moment are kept as "seen". The item has a change when the marketplace price or pack now
differs from the one seen: a smaller pack at the same price costs more per kg. It is compared
with the seen values, not with the restaurant's own, so a price the restaurant negotiated
itself is not reported as a change forever.

Update takes the marketplace pack and price; Dismiss keeps the restaurant's. Both make the
current marketplace price and pack the ones seen, so the change disappears. Update is refused
when the product is now sold another way (e.g. by count) than the ingredient is measured, as
its pack size would no longer mean the same thing; Dismiss still works.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.marketplace import repository
from app.modules.marketplace.add_service import KIND_WORDS
from app.modules.marketplace.service import MarketplaceError, MarketplaceStorageError
from app.modules.recipes import ingredient_service
from app.modules.vendors import copy_service


class PriceChangeNotFoundError(MarketplaceError):
    """One of the items has no pending price change (already reviewed, or never changed)."""


class PriceUpdateNotAllowedError(MarketplaceError):
    """The product is now sold another way than the ingredient is measured. The message is
    written for the user."""


@dataclass(frozen=True)
class PriceChange:
    vendor_item_id: UUID
    vendor_id: UUID
    vendor_name: str
    product_name: str
    kind: str  # how the product is sold now: mass, volume or count
    # The restaurant's item; its pack is in the base unit of the ingredient (g, ml or each)
    pack_description: str
    my_pack_size_base_unit: Decimal
    my_price_per_pack: Decimal
    # The marketplace now
    marketplace_pack_description: str
    marketplace_pack_size_base_unit: Decimal
    previous_marketplace_price: Decimal | None
    marketplace_price_per_pack: Decimal
    price_source: str
    price_updated_at: datetime
    # False when the product is now sold another way than the ingredient is measured
    can_update: bool
    # Why Update is refused, for the user; None when it is allowed
    update_refused_reason: str | None


def _changed(item: copy_service.LinkedItem, product: dict[str, Any]) -> bool:
    seen_pack = item.marketplace_pack_seen or item.pack_size_base_unit
    return bool(
        product["price_per_pack"] != item.marketplace_price_seen
        or product["pack_size_base_unit"] != seen_pack
    )


def _refused_reason(product: dict[str, Any], ingredient_kind: str | None) -> str | None:
    if ingredient_kind is None or ingredient_kind == product["kind"]:
        return None
    return (
        f"{product['product_name']} is now sold by {KIND_WORDS[product['kind']]}, but your "
        f"ingredient is measured by {KIND_WORDS[ingredient_kind]}. Keep your price instead."
    )


def list_price_changes(
    db: Session, restaurant_id: UUID, *, vendor_id: UUID | None = None
) -> list[PriceChange]:
    """The restaurant's copied items whose marketplace price changed since it was last seen."""
    items = copy_service.list_linked_items(db, restaurant_id, vendor_id=vendor_id)
    try:
        products = repository.get_products(db, [i.marketplace_product_id for i in items])
        ingredients = ingredient_service.get_ingredients(
            db, restaurant_id=restaurant_id, ingredient_ids=[i.ingredient_id for i in items]
        )
    except SQLAlchemyError as exc:
        raise MarketplaceStorageError from exc
    changes = []
    for item in items:
        product = products.get(item.marketplace_product_id)
        if product is None or not _changed(item, product):
            continue
        ingredient = ingredients.get(item.ingredient_id)
        refused = _refused_reason(product, ingredient.kind if ingredient else None)
        changes.append(
            PriceChange(
                vendor_item_id=item.id,
                vendor_id=item.vendor_id,
                vendor_name=item.vendor_name,
                product_name=product["product_name"],
                kind=product["kind"],
                pack_description=item.pack_description,
                my_pack_size_base_unit=item.pack_size_base_unit,
                my_price_per_pack=item.price_per_pack,
                marketplace_pack_description=product["pack_description"],
                marketplace_pack_size_base_unit=product["pack_size_base_unit"],
                previous_marketplace_price=item.marketplace_price_seen,
                marketplace_price_per_pack=product["price_per_pack"],
                price_source=product["price_source"],
                price_updated_at=product["price_updated_at"],
                can_update=refused is None,
                update_refused_reason=refused,
            )
        )
    return changes


def _review(
    db: Session,
    restaurant_id: UUID,
    item_ids: list[UUID],
    save: Callable[[Session, UUID, list[copy_service.MarketplacePrice]], None],
) -> int:
    pending = {c.vendor_item_id: c for c in list_price_changes(db, restaurant_id)}
    if any(item_id not in pending for item_id in item_ids):
        raise PriceChangeNotFoundError
    prices = [
        copy_service.MarketplacePrice(
            item_id=item_id,
            pack_description=pending[item_id].marketplace_pack_description,
            pack_size_base_unit=pending[item_id].marketplace_pack_size_base_unit,
            price_per_pack=pending[item_id].marketplace_price_per_pack,
        )
        for item_id in dict.fromkeys(item_ids)  # each item once, in the order given
    ]
    save(db, restaurant_id, prices)
    return len(prices)


def update_prices(db: Session, restaurant_id: UUID, item_ids: list[UUID]) -> int:
    """The items take the marketplace pack and price. Returns how many items changed. Refused,
    with nothing changed, when one of them is now sold another way than its ingredient."""
    pending = {c.vendor_item_id: c for c in list_price_changes(db, restaurant_id)}
    for item_id in item_ids:
        reason = pending[item_id].update_refused_reason if item_id in pending else None
        if reason is not None:
            raise PriceUpdateNotAllowedError(reason)
    return _review(db, restaurant_id, item_ids, copy_service.take_marketplace_prices)


def dismiss_changes(db: Session, restaurant_id: UUID, item_ids: list[UUID]) -> int:
    """The items keep their own price; the changes stop showing. Returns how many."""
    return _review(db, restaurant_id, item_ids, copy_service.keep_own_prices)
