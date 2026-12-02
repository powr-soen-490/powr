# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""The marketplace catalog tables and their seed (issue #186), on a real database."""

from decimal import Decimal

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import migrate_up
from app.modules.marketplace import repository
from tests.integration.helpers import add_restaurant

STALE_AFTER_DAYS = 30


def scalar(db: Connection, sql: str, **params: object) -> object:
    return db.execute(text(sql), params).scalar_one()


def test_seed_is_south_florida_sample_data(migrated: Connection) -> None:
    vendors = migrated.execute(
        text("SELECT name, region, country, contact_email FROM marketplace_vendors")
    ).all()
    assert len(vendors) == 6
    assert {(v.region, v.country) for v in vendors} == {("FL", "US")}
    # Made-up businesses only: no real email domain
    assert all(v.contact_email.endswith(".example") for v in vendors)
    sources = migrated.execute(text("SELECT DISTINCT price_source FROM marketplace_products"))
    assert all(source.startswith("Sample data") for (source,) in sources)


def test_three_feta_vendors_deliver_to_boca_raton(migrated: Connection) -> None:
    """Demo step 2 compares three vendors by price per kg for a restaurant in 33431."""
    rows = migrated.execute(
        text("""
            SELECT v.name, p.price_per_pack / p.pack_size_base_unit * 1000 AS per_kg
            FROM marketplace_products p
            JOIN marketplace_vendors v ON v.id = p.marketplace_vendor_id
            WHERE p.ingredient_name = 'Feta'
              AND EXISTS (
                  SELECT 1 FROM unnest(v.delivery_postal_prefixes) AS prefix
                  WHERE '33431' LIKE prefix || '%'
              )
            ORDER BY per_kg
        """)
    ).all()
    assert [row.name for row in rows] == [
        "Biscayne Kitchen Supply",
        "Palm Beach Fresh & Dairy",
        "Aegean Imports Wholesale",
    ]
    assert rows[0].per_kg == Decimal("11.5")


def test_exactly_one_product_is_stale(migrated: Connection) -> None:
    stale = migrated.execute(
        text("""
            SELECT sku FROM marketplace_products
            WHERE price_updated_at < now() - make_interval(days => :days)
        """),
        {"days": STALE_AFTER_DAYS},
    ).all()
    assert [row.sku for row in stale] == ["rice-50lb"]


def test_reference_prices_are_real_usda_numbers(migrated: Connection) -> None:
    rows = migrated.execute(
        text("SELECT * FROM marketplace_reference_prices WHERE slug = :slug"),
        {"slug": "usda-miami-tomatoes-vine-ripe-5x6"},
    ).one()
    assert (rows.price_low, rows.price_high) == (Decimal("40.00"), Decimal("46.00"))
    assert rows.source == "USDA AMS Market News, report MH_FV020"
    assert str(rows.reported_on) == "2026-12-01"
    count = scalar(migrated, "SELECT count(*) FROM marketplace_reference_prices")
    assert count == 13


def test_running_the_seed_again_updates_in_place(migrated_engine: Engine) -> None:
    with migrated_engine.begin() as db:
        db.execute(text("UPDATE marketplace_products SET price_per_pack = 1 WHERE sku = 'pita-24'"))
    migrate_up(migrated_engine)
    with migrated_engine.connect() as db:
        assert scalar(db, "SELECT count(*) FROM marketplace_vendors") == 6
        assert scalar(db, "SELECT count(*) FROM marketplace_products") == 40
        price = scalar(db, "SELECT price_per_pack FROM marketplace_products WHERE sku = 'pita-24'")
        assert price == Decimal("8.40")  # the seed is the source of truth


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("delivery_weekdays", "'{7}'"),
        ("delivery_weekdays", "'{}'"),
        ("delivery_postal_prefixes", "'{}'"),
        ("country", "'MX'"),
        ("order_minimum_amount", "-1"),
    ],
)
def test_vendor_rules(migrated: Connection, column: str, value: str) -> None:
    with pytest.raises(IntegrityError):
        migrated.execute(text(f"UPDATE marketplace_vendors SET {column} = {value}"))


@pytest.mark.parametrize(
    ("column", "value"),
    [("pack_size_base_unit", "0"), ("price_per_pack", "-1"), ("kind", "'weight'")],
)
def test_product_rules(migrated: Connection, column: str, value: str) -> None:
    with pytest.raises(IntegrityError):
        migrated.execute(text(f"UPDATE marketplace_products SET {column} = {value}"))


def test_reference_price_range_must_be_in_order(migrated: Connection) -> None:
    with pytest.raises(IntegrityError):
        migrated.execute(text("UPDATE marketplace_reference_prices SET price_high = 0"))


def add_copy(db: Connection, restaurant_id: object, marketplace_vendor_id: object) -> None:
    db.execute(
        text("""
            INSERT INTO vendors (restaurant_id, name, marketplace_vendor_id, source)
            VALUES (:restaurant_id, 'Copy', :marketplace_vendor_id, 'marketplace')
        """),
        {"restaurant_id": restaurant_id, "marketplace_vendor_id": marketplace_vendor_id},
    )


def test_a_restaurant_adds_a_marketplace_vendor_once(migrated: Connection) -> None:
    aegean = scalar(migrated, "SELECT id FROM marketplace_vendors WHERE slug = 'aegean-imports'")
    mykonos, other = add_restaurant(migrated), add_restaurant(migrated, "Other")
    add_copy(migrated, mykonos, aegean)
    add_copy(migrated, other, aegean)  # another restaurant may add it too
    with pytest.raises(IntegrityError, match="uq_vendors_marketplace_vendor"):
        add_copy(migrated, mykonos, aegean)


def test_copies_survive_when_the_marketplace_entry_is_removed(migrated: Connection) -> None:
    aegean = scalar(migrated, "SELECT id FROM marketplace_vendors WHERE slug = 'aegean-imports'")
    mykonos = add_restaurant(migrated)
    add_copy(migrated, mykonos, aegean)
    migrated.execute(text("DELETE FROM marketplace_vendors WHERE id = :id"), {"id": aegean})
    link = scalar(
        migrated, "SELECT marketplace_vendor_id FROM vendors WHERE restaurant_id = :r", r=mykonos
    )
    assert link is None


def test_a_cut_search_keeps_the_cheapest_prices(
    migrated: Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The database orders before LIMIT, so a search with many matches never drops the cheapest
    quote of a kind (kg, L, each), and the cheapest of every kind comes first."""
    db = Session(bind=migrated)
    area = {"country": "US", "postal_code": "33431"}
    monkeypatch.setattr(repository, "SEARCH_LIMIT", 1)
    [feta] = repository.search_products(db, **area, query="feta")
    assert feta["vendor_name"] == "Biscayne Kitchen Supply"  # $11.50/kg, not any feta
    [tomato] = repository.search_reference_prices(db, country="US", region="FL", query="tomato")
    assert tomato["price_low"] == Decimal("35.00")  # Roma, $3.09/kg, the lower of the two

    monkeypatch.setattr(repository, "SEARCH_LIMIT", 3)
    rows = repository.search_products(db, **area, query="")
    assert {row["kind"] for row in rows} == {"mass", "volume", "count"}


def test_restarting_without_changes_keeps_the_dates(migrated_engine: Engine) -> None:
    """A restart that changes nothing writes nothing, so "Updated <date>" stays real; a
    changed price gets a new date."""
    week = "now() - interval '7 days'"
    with migrated_engine.begin() as db:
        db.execute(
            text(f"UPDATE marketplace_products SET price_updated_at = {week}, updated_at = {week}")
        )
        db.execute(text("UPDATE marketplace_products SET price_per_pack = 1 WHERE sku = 'pita-24'"))
    migrate_up(migrated_engine)
    with migrated_engine.connect() as db:
        recent = "count(*) FILTER (WHERE updated_at > now() - interval '1 day')"
        assert scalar(db, f"SELECT {recent} FROM marketplace_products") == 1  # only the pita
        unchanged = "SELECT price_updated_at < now() - interval '6 days' FROM marketplace_products"
        assert scalar(db, f"{unchanged} WHERE sku = 'feta-2kg'") is True
        assert scalar(db, f"{unchanged} WHERE sku = 'pita-24'") is False
