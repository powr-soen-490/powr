# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Browsing and comparing the marketplace through the API, on the real seed (issue #186)."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

ClientFactory = Callable[[], TestClient]
SignUp = Callable[[TestClient, str], dict[str, Any]]

# The marketplace lives on the Vendors page, behind the page_inventory flag.
pytestmark = pytest.mark.usefixtures("vendors_page_enabled")

ADDRESSES = {
    "boca": ("1 Main St", "Boca Raton", "FL", "33431", "US"),
    "lauderdale": ("1 Las Olas Blvd", "Fort Lauderdale", "FL", "33301", "US"),
    "montreal": ("1 Rue Sainte-Catherine", "Montreal", "QC", "H2X 1Y4", "CA"),
}


@pytest.fixture
def restaurant_in(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> Callable[[str], tuple[TestClient, str]]:
    """Signs up an owner whose restaurant is at one of ADDRESSES; returns (client, id)."""

    def make(place: str) -> tuple[TestClient, str]:
        line1, city, region, postal_code, country = ADDRESSES[place]
        client = make_client()
        restaurant_id = sign_up_owner(client, f"owner@{place}.example")["restaurant_id"]
        saved = client.put(
            "/api/restaurant/address",
            json={
                "address_line1": line1,
                "city": city,
                "region": region,
                "postal_code": postal_code,
                "country": country,
            },
        )
        assert saved.status_code == 200, saved.text
        return client, restaurant_id

    return make


def compare(client: TestClient, query: str) -> list[dict[str, Any]]:
    response = client.get("/api/marketplace/products", params={"q": query})
    assert response.status_code == 200, response.text
    rows: list[dict[str, Any]] = response.json()
    return rows


def test_without_an_address_the_marketplace_asks_for_one(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    owner = make_client()
    sign_up_owner(owner, "owner@mykonos.example")
    assert owner.get("/api/marketplace/vendors").status_code == 409
    assert owner.get("/api/marketplace/products", params={"q": "feta"}).status_code == 409


def test_boca_raton_sees_the_vendors_that_deliver_there(
    restaurant_in: Callable[[str], tuple[TestClient, str]],
) -> None:
    client, _ = restaurant_in("boca")
    vendors = client.get("/api/marketplace/vendors").json()
    assert [v["name"] for v in vendors] == [
        "Aegean Imports Wholesale",
        "Biscayne Kitchen Supply",
        "Gulfstream Meats & Poultry",
        "Palm Beach Fresh & Dairy",
        "Sunshine Coast Produce",
    ]  # not Everglades Dairy & Eggs: it delivers to Broward and Miami-Dade only
    aegean = vendors[0]
    assert aegean["delivery_weekdays"] == [0, 2, 4]
    assert aegean["my_vendor_id"] is None
    feta = next(p for p in aegean["products"] if p["ingredient_name"] == "Feta")
    assert (feta["unit"], feta["price_per_unit"], feta["is_stale"]) == ("kg", "13.90", False)


def test_area_is_matched_by_postal_code_prefix(
    restaurant_in: Callable[[str], tuple[TestClient, str]],
) -> None:
    lauderdale, _ = restaurant_in("lauderdale")
    names = {v["name"] for v in lauderdale.get("/api/marketplace/vendors").json()}
    assert "Everglades Dairy & Eggs" in names
    assert "Palm Beach Fresh & Dairy" not in names  # delivers to 334 only

    montreal, _ = restaurant_in("montreal")
    assert montreal.get("/api/marketplace/vendors").json() == []
    assert compare(montreal, "tomato") == []  # USDA Miami prices are for Florida only


def test_compare_feta_by_price_per_kg(
    restaurant_in: Callable[[str], tuple[TestClient, str]],
) -> None:
    client, _ = restaurant_in("boca")
    rows = compare(client, "FETA")
    assert [(r["vendor"]["name"], r["price_per_unit"]) for r in rows] == [
        ("Biscayne Kitchen Supply", "11.50"),
        ("Palm Beach Fresh & Dairy", "12.50"),
        ("Aegean Imports Wholesale", "13.90"),
    ]
    assert {r["type"] for r in rows} == {"quote"}
    assert rows[0]["pack_description"] == "Case of 6 x 1 kg"
    assert Decimal(rows[0]["vendor"]["order_minimum_amount"]) == Decimal(400)


def test_reference_prices_are_labelled_and_never_quotes(
    restaurant_in: Callable[[str], tuple[TestClient, str]],
) -> None:
    client, _ = restaurant_in("boca")
    rows = compare(client, "tomato")
    references = [r for r in rows if r["type"] == "reference"]
    assert {r["ingredient_name"] for r in references} == {"Tomatoes", "Roma tomatoes"}
    vine = next(r for r in references if r["ingredient_name"] == "Tomatoes")
    # USDA: 40.00 to 46.00 for a 25 lb carton
    assert (vine["price_per_unit"], vine["price_per_unit_high"]) == ("3.53", "4.06")
    assert vine["vendor"] is None
    assert vine["market_name"] == "Miami Terminal Market"
    assert vine["source"] == "USDA AMS Market News, report MH_FV020"
    per_kg = [Decimal(r["price_per_unit"]) for r in rows]
    assert per_kg == sorted(per_kg)  # cheapest first


def test_old_prices_are_stale(restaurant_in: Callable[[str], tuple[TestClient, str]]) -> None:
    client, _ = restaurant_in("boca")
    (rice,) = compare(client, "rice")
    assert rice["is_stale"] is True
    assert all(not row["is_stale"] for row in compare(client, "feta"))


def test_search_text_is_not_a_pattern(
    restaurant_in: Callable[[str], tuple[TestClient, str]],
) -> None:
    client, _ = restaurant_in("boca")
    # % finds only names with a real % in them, not every product
    names = {row["product_name"] for row in compare(client, "%")}
    assert names == {"Plain Greek yogurt, 2%", "Strained Greek yogurt, 10%"}
    assert compare(client, "_") == []


def test_vendors_already_added_are_marked(
    restaurant_in: Callable[[str], tuple[TestClient, str]], migrated_engine: Engine
) -> None:
    client, restaurant_id = restaurant_in("boca")
    other, _ = restaurant_in("lauderdale")
    # Phase 4 adds the real "Add to my vendors"; here the copy is made directly.
    with migrated_engine.begin() as db:
        own_id = db.execute(
            text("""
                INSERT INTO vendors (restaurant_id, name, source, marketplace_vendor_id)
                SELECT :restaurant_id, name, 'marketplace', id
                FROM marketplace_vendors WHERE slug = 'aegean-imports'
                RETURNING id
            """),
            {"restaurant_id": restaurant_id},
        ).scalar_one()

    aegean = client.get("/api/marketplace/vendors").json()[0]
    assert aegean["my_vendor_id"] == str(own_id)
    feta = next(r for r in compare(client, "feta") if r["vendor"]["name"].startswith("Aegean"))
    assert feta["vendor"]["my_vendor_id"] == str(own_id)
    # Another restaurant's copy is not theirs
    other_aegean = other.get("/api/marketplace/vendors").json()[0]
    assert other_aegean["my_vendor_id"] is None
    mine = next(v for v in client.get("/api/vendors").json() if v["id"] == str(own_id))
    assert mine["marketplace_vendor_id"] == aegean["id"]


def test_marketplace_needs_a_session(make_client: ClientFactory) -> None:
    assert make_client().get("/api/marketplace/vendors").status_code == 401
