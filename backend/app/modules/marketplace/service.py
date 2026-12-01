# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Marketplace rules: which vendors a restaurant sees, unit prices and stale prices.

No HTTP handling here. The restaurant's address comes from the restaurants service and its
own vendors from the vendors service, never from their repositories.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Literal
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.marketplace import repository
from app.modules.restaurants import service as restaurants_service
from app.modules.vendors import service as vendors_service

# Prices older than this are shown as stale.
STALE_AFTER = timedelta(days=30)

# Pack sizes are stored in the base unit of the kind (g, ml, each). Prices are compared per
# kg, L or each, so a 2 kg tub and a case of 6 x 1 kg can be put side by side.
UNIT_BY_KIND: dict[str, tuple[str, Decimal]] = {
    "mass": ("kg", Decimal(1000)),
    "volume": ("L", Decimal(1000)),
    "count": ("each", Decimal(1)),
}

CENT = Decimal("0.01")


class MarketplaceError(Exception):
    """Base class for marketplace errors the API turns into HTTP responses."""


class AddressRequiredError(MarketplaceError):
    """The restaurant has no address yet, so there is no area to show vendors for."""


class MarketplaceStorageError(MarketplaceError):
    """The database failed while reading the marketplace."""


@dataclass(frozen=True)
class Product:
    id: UUID
    ingredient_name: str
    product_name: str
    kind: str
    unit: str  # kg, L or each
    pack_description: str
    pack_size_base_unit: Decimal
    price_per_pack: Decimal
    price_per_unit: Decimal
    price_source: str
    price_updated_at: datetime
    is_stale: bool


@dataclass(frozen=True)
class MarketplaceVendor:
    id: UUID
    name: str
    description: str | None
    contact_email: str | None
    contact_phone: str | None
    city: str
    region: str
    delivery_weekdays: tuple[int, ...]
    order_minimum_amount: Decimal | None
    # The restaurant's own copy of this vendor, when it already added it
    my_vendor_id: UUID | None
    products: tuple[Product, ...]


@dataclass(frozen=True)
class VendorSummary:
    id: UUID
    name: str
    city: str
    delivery_weekdays: tuple[int, ...]
    order_minimum_amount: Decimal | None
    my_vendor_id: UUID | None


@dataclass(frozen=True)
class PriceComparison:
    """One row of the comparison table: a vendor's quote or a reference price."""

    type: Literal["quote", "reference"]
    id: UUID
    ingredient_name: str
    product_name: str
    kind: str
    unit: str
    pack_description: str
    pack_size_base_unit: Decimal
    # A reference price is a range; a quote has no high price
    price_per_pack: Decimal
    price_per_pack_high: Decimal | None
    price_per_unit: Decimal
    price_per_unit_high: Decimal | None
    source: str
    price_updated_at: datetime
    is_stale: bool
    vendor: VendorSummary | None  # None for a reference price
    market_name: str | None  # only for a reference price


def unit_for(kind: str) -> str:
    return UNIT_BY_KIND[kind][0]


def price_per_unit(price_per_pack: Decimal, pack_size_base_unit: Decimal, kind: str) -> Decimal:
    """The exact price of one kg, L or each. Rounded only when shown (to_cents)."""
    return price_per_pack / pack_size_base_unit * UNIT_BY_KIND[kind][1]


def to_cents(amount: Decimal) -> Decimal:
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def is_stale(price_updated_at: datetime, now: datetime) -> bool:
    return now - price_updated_at > STALE_AFTER


def _start_of_day(day: date) -> datetime:
    return datetime.combine(day, time(), tzinfo=UTC)


def restaurant_area(db: Session, restaurant_id: UUID) -> restaurants_service.Address:
    try:
        address = restaurants_service.get_restaurant(db, restaurant_id).address
    except restaurants_service.RestaurantError as exc:
        raise MarketplaceStorageError from exc
    if address is None:
        raise AddressRequiredError
    return address


def _my_copies(db: Session, restaurant_id: UUID) -> dict[UUID, UUID]:
    """marketplace vendor id -> the restaurant's own vendor id, for vendors it already added."""
    return {
        v.marketplace_vendor_id: v.id
        for v in vendors_service.list_vendors(db, restaurant_id)
        if v.marketplace_vendor_id is not None
    }


def _product(row: dict[str, Any], now: datetime) -> Product:
    exact = price_per_unit(row["price_per_pack"], row["pack_size_base_unit"], row["kind"])
    return Product(
        id=row["id"],
        ingredient_name=row["ingredient_name"],
        product_name=row["product_name"],
        kind=row["kind"],
        unit=unit_for(row["kind"]),
        pack_description=row["pack_description"],
        pack_size_base_unit=row["pack_size_base_unit"],
        price_per_pack=row["price_per_pack"],
        price_per_unit=to_cents(exact),
        price_source=row["price_source"],
        price_updated_at=row["price_updated_at"],
        is_stale=is_stale(row["price_updated_at"], now),
    )


def browse_vendors(
    db: Session, restaurant_id: UUID, *, now: datetime | None = None
) -> list[MarketplaceVendor]:
    """Vendors that deliver to the restaurant's postal code, with everything they sell."""
    now = now or datetime.now(UTC)
    address = restaurant_area(db, restaurant_id)
    try:
        vendors = repository.list_vendors_delivering_to(
            db, country=address.country, postal_code=address.postal_code
        )
        products = repository.list_products_of(db, [v["id"] for v in vendors])
        copies = _my_copies(db, restaurant_id)
    except SQLAlchemyError as exc:
        raise MarketplaceStorageError from exc

    by_vendor: dict[UUID, list[Product]] = {}
    for row in products:
        by_vendor.setdefault(row["marketplace_vendor_id"], []).append(_product(row, now))
    return [
        MarketplaceVendor(
            id=v["id"],
            name=v["name"],
            description=v["description"],
            contact_email=v["contact_email"],
            contact_phone=v["contact_phone"],
            city=v["city"],
            region=v["region"],
            delivery_weekdays=tuple(v["delivery_weekdays"]),
            order_minimum_amount=v["order_minimum_amount"],
            my_vendor_id=copies.get(v["id"]),
            products=tuple(by_vendor.get(v["id"], [])),
        )
        for v in vendors
    ]


def _quote(row: dict[str, Any], copies: dict[UUID, UUID], now: datetime) -> PriceComparison:
    product = _product(row, now)
    vendor_id = row["marketplace_vendor_id"]
    return PriceComparison(
        type="quote",
        id=product.id,
        ingredient_name=product.ingredient_name,
        product_name=product.product_name,
        kind=product.kind,
        unit=product.unit,
        pack_description=product.pack_description,
        pack_size_base_unit=product.pack_size_base_unit,
        price_per_pack=product.price_per_pack,
        price_per_pack_high=None,
        price_per_unit=product.price_per_unit,
        price_per_unit_high=None,
        source=product.price_source,
        price_updated_at=product.price_updated_at,
        is_stale=product.is_stale,
        vendor=VendorSummary(
            id=vendor_id,
            name=row["vendor_name"],
            city=row["vendor_city"],
            delivery_weekdays=tuple(row["vendor_delivery_weekdays"]),
            order_minimum_amount=row["vendor_order_minimum_amount"],
            my_vendor_id=copies.get(vendor_id),
        ),
        market_name=None,
    )


def _reference(row: dict[str, Any], now: datetime) -> PriceComparison:
    kind, size = row["kind"], row["pack_size_base_unit"]
    reported_at = _start_of_day(row["reported_on"])
    return PriceComparison(
        type="reference",
        id=row["id"],
        ingredient_name=row["ingredient_name"],
        product_name=row["description"],
        kind=kind,
        unit=unit_for(kind),
        pack_description=row["pack_description"],
        pack_size_base_unit=size,
        price_per_pack=row["price_low"],
        price_per_pack_high=row["price_high"],
        price_per_unit=to_cents(price_per_unit(row["price_low"], size, kind)),
        price_per_unit_high=to_cents(price_per_unit(row["price_high"], size, kind)),
        source=row["source"],
        price_updated_at=reported_at,
        is_stale=is_stale(reported_at, now),
        vendor=None,
        market_name=row["market_name"],
    )


def _comparison_order(row: PriceComparison) -> tuple[str, Decimal, str]:
    # Same unit together, cheapest first (exact price, so rounding never reorders rows).
    exact = price_per_unit(row.price_per_pack, row.pack_size_base_unit, row.kind)
    return (row.unit, exact, row.vendor.name if row.vendor else "")


def compare_prices(
    db: Session, restaurant_id: UUID, query: str, *, now: datetime | None = None
) -> list[PriceComparison]:
    """Every quote from vendors near the restaurant, and every reference price for its state
    or province, whose name contains the query, cheapest per kg, L or each first."""
    now = now or datetime.now(UTC)
    address = restaurant_area(db, restaurant_id)
    query = query.strip()
    try:
        quotes = repository.search_products(
            db, country=address.country, postal_code=address.postal_code, query=query
        )
        references = repository.search_reference_prices(
            db, country=address.country, region=address.region, query=query
        )
        copies = _my_copies(db, restaurant_id)
    except SQLAlchemyError as exc:
        raise MarketplaceStorageError from exc

    rows = [_quote(r, copies, now) for r in quotes] + [_reference(r, now) for r in references]
    return sorted(rows, key=_comparison_order)
