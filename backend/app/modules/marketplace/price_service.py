# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Marketplace price changes (issue #186).

When an item was copied from the marketplace, the marketplace price at that moment is kept as
"seen". The price has changed when the marketplace price now differs from the one seen. It is
compared with the seen price, not with the restaurant's own price, so a price the restaurant
negotiated itself is not reported as a change forever.

Update takes the marketplace pack and price; Dismiss keeps the restaurant's price. Both make
the current marketplace price the one seen, so the change disappears.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.marketplace import repository
from app.modules.marketplace.service import MarketplaceError, MarketplaceStorageError
from app.modules.vendors import copy_service


class PriceChangeNotFoundError(MarketplaceError):
    """One of the items has no pending price change (already reviewed, or never changed)."""


@dataclass(frozen=True)
class PriceChange:
    vendor_item_id: UUID
    vendor_id: UUID
    vendor_name: str
    product_name: str
    # The restaurant's item
    pack_description: str
    my_price_per_pack: Decimal
    # The marketplace now
    marketplace_pack_description: str
    marketplace_pack_size_base_unit: Decimal
    previous_marketplace_price: Decimal | None
    marketplace_price_per_pack: Decimal
    price_source: str
    price_updated_at: datetime


def list_price_changes(
    db: Session, restaurant_id: UUID, *, vendor_id: UUID | None = None
) -> list[PriceChange]:
    """The restaurant's copied items whose marketplace price changed since it was last seen."""
    items = copy_service.list_linked_items(db, restaurant_id, vendor_id=vendor_id)
    try:
        products = repository.get_products(db, [i.marketplace_product_id for i in items])
    except SQLAlchemyError as exc:
        raise MarketplaceStorageError from exc
    changes = []
    for item in items:
        product = products.get(item.marketplace_product_id)
        if product is None or product["price_per_pack"] == item.marketplace_price_seen:
            continue
        changes.append(
            PriceChange(
                vendor_item_id=item.id,
                vendor_id=item.vendor_id,
                vendor_name=item.vendor_name,
                product_name=product["product_name"],
                pack_description=item.pack_description,
                my_price_per_pack=item.price_per_pack,
                marketplace_pack_description=product["pack_description"],
                marketplace_pack_size_base_unit=product["pack_size_base_unit"],
                previous_marketplace_price=item.marketplace_price_seen,
                marketplace_price_per_pack=product["price_per_pack"],
                price_source=product["price_source"],
                price_updated_at=product["price_updated_at"],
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
    """The items take the marketplace pack and price. Returns how many items changed."""
    return _review(db, restaurant_id, item_ids, copy_service.take_marketplace_prices)


def dismiss_changes(db: Session, restaurant_id: UUID, item_ids: list[UUID]) -> int:
    """The items keep their own price; the changes stop showing. Returns how many."""
    return _review(db, restaurant_id, item_ids, copy_service.keep_own_prices)
