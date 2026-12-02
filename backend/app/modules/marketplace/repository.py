# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Database queries for the marketplace catalog.

The catalog tables have no restaurant_id: they are shared and read-only. What a restaurant may
see is decided by its address, passed in by the service.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

SEARCH_LIMIT = 100
# Orders a search before LIMIT cuts it, so the cheapest prices are the ones kept: the cheapest
# per base unit of each kind first, then the second cheapest of each kind, and so on. Kinds
# (kg, L, each) cannot be compared by price, so ranking within each kind keeps one busy kind
# from pushing the others out.
_PRODUCTS_CHEAPEST_FIRST = """
    ORDER BY row_number() OVER (
        PARTITION BY p.kind ORDER BY p.price_per_pack / p.pack_size_base_unit
    ), p.kind"""
_REFERENCES_CHEAPEST_FIRST = """
    ORDER BY row_number() OVER (PARTITION BY kind ORDER BY price_low / pack_size_base_unit), kind"""

# A vendor delivers to a postal code when the code starts with one of its prefixes.
# Spaces are ignored, so the prefix H3A matches the Canadian code "H3A 0G4".
_DELIVERS_TO = """
    v.country = :country
    AND EXISTS (
        SELECT 1 FROM unnest(v.delivery_postal_prefixes) AS prefix
        WHERE replace(:postal_code, ' ', '') LIKE replace(prefix, ' ', '') || '%'
    )
"""

_VENDOR_COLS = """
    v.id, v.name, v.description, v.contact_email, v.contact_phone, v.city, v.region,
    v.delivery_weekdays, v.order_minimum_amount
"""

_PRODUCT_COLS = """
    p.id, p.marketplace_vendor_id, p.ingredient_name, p.product_name, p.kind,
    p.pack_description, p.pack_size_base_unit, p.price_per_pack, p.price_source,
    p.price_updated_at
"""


def _escape_like(value: str) -> str:
    """Postgres LIKE escapes with a backslash by default."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_vendors_delivering_to(
    db: Session, *, country: str, postal_code: str
) -> list[dict[str, Any]]:
    rows = db.execute(
        text(f"""
            SELECT {_VENDOR_COLS}
            FROM marketplace_vendors v
            WHERE {_DELIVERS_TO}
            ORDER BY v.name
        """),
        {"country": country, "postal_code": postal_code},
    ).mappings()
    return [dict(row) for row in rows]


def get_vendor_delivering_to(
    db: Session, vendor_id: UUID, *, country: str, postal_code: str
) -> dict[str, Any] | None:
    """The vendor, or None if it does not exist or does not deliver to the postal code."""
    row = (
        db.execute(
            text(f"""
                SELECT {_VENDOR_COLS}
                FROM marketplace_vendors v
                WHERE v.id = :vendor_id AND {_DELIVERS_TO}
            """),
            {"vendor_id": vendor_id, "country": country, "postal_code": postal_code},
        )
        .mappings()
        .first()
    )
    return dict(row) if row else None


def list_products_of(db: Session, vendor_ids: list[UUID]) -> list[dict[str, Any]]:
    if not vendor_ids:
        return []
    statement = text(f"""
        SELECT {_PRODUCT_COLS}
        FROM marketplace_products p
        WHERE p.marketplace_vendor_id IN :vendor_ids
        ORDER BY lower(p.ingredient_name), p.product_name
    """).bindparams(bindparam("vendor_ids", expanding=True))
    return [dict(row) for row in db.execute(statement, {"vendor_ids": vendor_ids}).mappings()]


def search_products(
    db: Session, *, country: str, postal_code: str, query: str
) -> list[dict[str, Any]]:
    """Products whose ingredient or product name contains the query, from vendors that deliver
    to the postal code. Each row also carries its vendor's columns, prefixed with vendor_."""
    rows = db.execute(
        text(f"""
            SELECT {_PRODUCT_COLS},
                   v.name AS vendor_name, v.city AS vendor_city,
                   v.delivery_weekdays AS vendor_delivery_weekdays,
                   v.order_minimum_amount AS vendor_order_minimum_amount
            FROM marketplace_products p
            JOIN marketplace_vendors v ON v.id = p.marketplace_vendor_id
            WHERE {_DELIVERS_TO}
              AND (p.ingredient_name ILIKE :contains OR p.product_name ILIKE :contains)
            {_PRODUCTS_CHEAPEST_FIRST}
            LIMIT {SEARCH_LIMIT}
        """),
        {
            "country": country,
            "postal_code": postal_code,
            "contains": f"%{_escape_like(query)}%",
        },
    ).mappings()
    return [dict(row) for row in rows]


def search_reference_prices(
    db: Session, *, country: str, region: str, query: str
) -> list[dict[str, Any]]:
    """Reference prices for the restaurant's state or province whose name contains the query."""
    rows = db.execute(
        text(f"""
            SELECT id, ingredient_name, description, kind, pack_description,
                   pack_size_base_unit, price_low, price_high, market_name, source, reported_on
            FROM marketplace_reference_prices
            WHERE country = :country
              AND region = :region
              AND (ingredient_name ILIKE :contains OR description ILIKE :contains)
            {_REFERENCES_CHEAPEST_FIRST}
            LIMIT {SEARCH_LIMIT}
        """),
        {"country": country, "region": region, "contains": f"%{_escape_like(query)}%"},
    ).mappings()
    return [dict(row) for row in rows]


def get_products(db: Session, product_ids: list[UUID]) -> dict[UUID, dict[str, Any]]:
    """The products with these ids, by id. Ids that no longer exist are left out."""
    if not product_ids:
        return {}
    statement = text(f"""
        SELECT {_PRODUCT_COLS} FROM marketplace_products p WHERE p.id IN :product_ids
    """).bindparams(bindparam("product_ids", expanding=True))
    rows = db.execute(statement, {"product_ids": product_ids}).mappings()
    return {row["id"]: dict(row) for row in rows}
