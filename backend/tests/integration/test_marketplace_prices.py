# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Reviewing marketplace price changes of copied items, through the API (issue #186)."""

import uuid
from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

ClientFactory = Callable[[], TestClient]
SignUp = Callable[[TestClient, str], dict[str, Any]]

pytestmark = pytest.mark.usefixtures("vendors_page_enabled")

BOCA = {
    "address_line1": "1 Main St",
    "city": "Boca Raton",
    "region": "FL",
    "postal_code": "33431",
    "country": "US",
}
CHANGES = "/api/marketplace/price-changes"


def sign_up_in_boca(client: TestClient, sign_up_owner: SignUp, email: str) -> None:
    sign_up_owner(client, email)
    assert client.put("/api/restaurant/address", json=BOCA).status_code == 200


def add(client: TestClient, vendor_name: str, *names: str) -> dict[str, Any]:
    """Adds the vendor with its products for these ingredients, each to a new ingredient."""
    vendor = next(
        v for v in client.get("/api/marketplace/vendors").json() if v["name"] == vendor_name
    )
    choices = []
    for name in names:
        product = next(p for p in vendor["products"] if p["ingredient_name"] == name)
        unit = {"mass": "g", "volume": "ml", "count": "each"}[product["kind"]]
        ingredient = client.post("/api/ingredients", json={"name": name, "base_unit": unit})
        choices.append(
            {"marketplace_product_id": product["id"], "ingredient_id": ingredient.json()["id"]}
        )
    response = client.post(
        f"/api/marketplace/vendors/{vendor['id']}/add", json={"products": choices}
    )
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


@pytest.fixture
def owner(make_client: ClientFactory, sign_up_owner: SignUp) -> TestClient:
    client = make_client()
    sign_up_in_boca(client, sign_up_owner, "owner@mykonos.example")
    return client


@pytest.fixture
def set_marketplace(migrated_engine: Engine) -> Callable[..., None]:
    """Changes a product in the catalog, the way editing the seed and restarting would."""

    def set_product(sku: str, vendor_slug: str, **values: object) -> None:
        assignments = ", ".join(f"{column} = :{column}" for column in values)
        with migrated_engine.begin() as db:
            db.execute(
                text(f"""
                    UPDATE marketplace_products SET {assignments}
                    WHERE sku = :sku AND marketplace_vendor_id =
                        (SELECT id FROM marketplace_vendors WHERE slug = :slug)
                """),
                {**values, "sku": sku, "slug": vendor_slug},
            )

    return set_product


def my_item(client: TestClient, vendor_id: str) -> dict[str, Any]:
    (item,) = client.get(f"/api/vendors/{vendor_id}/items").json()
    return item  # type: ignore[no-any-return]


def test_no_changes_right_after_adding(owner: TestClient) -> None:
    add(owner, "Aegean Imports Wholesale", "Feta")
    assert owner.get(CHANGES).json() == []


def test_a_new_marketplace_price_is_shown(
    owner: TestClient, set_marketplace: Callable[..., None]
) -> None:
    added = add(owner, "Aegean Imports Wholesale", "Feta")
    set_marketplace("feta-2kg", "aegean-imports", price_per_pack=Decimal("30.00"))

    (change,) = owner.get(CHANGES).json()
    assert change["vendor_item_id"] == added["added_items"][0]["id"]
    assert change["vendor_name"] == "Aegean Imports Wholesale"
    assert change["product_name"] == "Greek PDO feta, barrel-aged"
    assert (
        change["my_price_per_pack"],
        change["previous_marketplace_price"],
        change["marketplace_price_per_pack"],
    ) == ("27.80", "27.80", "30.00")
    # Filtered to one vendor, as on its card
    vendor_id = added["vendor"]["id"]
    assert len(owner.get(CHANGES, params={"vendor_id": vendor_id}).json()) == 1
    assert owner.get(CHANGES, params={"vendor_id": str(uuid.uuid4())}).json() == []


def test_update_takes_the_marketplace_pack_and_price(
    owner: TestClient, set_marketplace: Callable[..., None]
) -> None:
    added = add(owner, "Aegean Imports Wholesale", "Feta")
    set_marketplace(
        "feta-2kg",
        "aegean-imports",
        price_per_pack=Decimal("40.50"),
        pack_description="3 kg tub",
        pack_size_base_unit=Decimal(3000),
    )
    item_id = added["added_items"][0]["id"]
    response = owner.post(f"{CHANGES}/update", json={"vendor_item_ids": [item_id]})
    assert response.json() == {"updated_count": 1}

    item = my_item(owner, added["vendor"]["id"])
    assert item["pack_description"] == "3 kg tub"
    assert (Decimal(item["pack_size_base_unit"]), Decimal(item["price_per_pack"])) == (
        Decimal(3000),
        Decimal("40.50"),
    )
    assert owner.get(CHANGES).json() == []


def test_dismiss_keeps_my_price_until_the_next_change(
    owner: TestClient, set_marketplace: Callable[..., None]
) -> None:
    added = add(owner, "Aegean Imports Wholesale", "Feta")
    item_id = added["added_items"][0]["id"]
    set_marketplace("feta-2kg", "aegean-imports", price_per_pack=Decimal("30.00"))
    response = owner.post(f"{CHANGES}/dismiss", json={"vendor_item_ids": [item_id]})
    assert response.json() == {"updated_count": 1}
    assert Decimal(my_item(owner, added["vendor"]["id"])["price_per_pack"]) == Decimal("27.80")
    assert owner.get(CHANGES).json() == []

    set_marketplace("feta-2kg", "aegean-imports", price_per_pack=Decimal("31.00"))
    (change,) = owner.get(CHANGES).json()
    assert (change["previous_marketplace_price"], change["marketplace_price_per_pack"]) == (
        "30.00",
        "31.00",
    )


def test_my_own_price_is_not_a_change(owner: TestClient) -> None:
    added = add(owner, "Aegean Imports Wholesale", "Feta")
    item = added["added_items"][0]
    response = owner.put(
        f"/api/vendors/items/{item['id']}",
        json={
            "pack_description": item["pack_description"],
            "pack_size_base_unit": item["pack_size_base_unit"],
            "price_per_pack": "25.00",  # negotiated with the vendor
        },
    )
    assert response.status_code == 200, response.text
    assert owner.get(CHANGES).json() == []


def test_update_all_in_one_call(owner: TestClient, set_marketplace: Callable[..., None]) -> None:
    added = add(owner, "Aegean Imports Wholesale", "Feta", "Pita")
    set_marketplace("feta-2kg", "aegean-imports", price_per_pack=Decimal("29.00"))
    set_marketplace("pita-24", "aegean-imports", price_per_pack=Decimal("9.00"))
    ids = [change["vendor_item_id"] for change in owner.get(CHANGES).json()]
    assert sorted(ids) == sorted(item["id"] for item in added["added_items"])
    response = owner.post(f"{CHANGES}/update", json={"vendor_item_ids": [*ids, ids[0]]})
    assert response.json() == {"updated_count": 2}  # a repeated id counts once
    assert owner.get(CHANGES).json() == []


def test_only_pending_changes_of_my_restaurant_can_be_reviewed(
    owner: TestClient,
    make_client: ClientFactory,
    sign_up_owner: SignUp,
    set_marketplace: Callable[..., None],
) -> None:
    added = add(owner, "Aegean Imports Wholesale", "Feta")
    item_id = added["added_items"][0]["id"]
    # No pending change yet
    response = owner.post(f"{CHANGES}/update", json={"vendor_item_ids": [item_id]})
    assert response.status_code == 404
    assert response.json()["detail"] == "This price change was already reviewed. Refresh the list."

    set_marketplace("feta-2kg", "aegean-imports", price_per_pack=Decimal("30.00"))
    other = make_client()
    sign_up_in_boca(other, sign_up_owner, "owner@other.example")
    assert other.get(CHANGES).json() == []
    stolen = other.post(f"{CHANGES}/update", json={"vendor_item_ids": [item_id]})
    assert stolen.status_code == 404
    assert Decimal(my_item(owner, added["vendor"]["id"])["price_per_pack"]) == Decimal("27.80")


def test_a_new_pack_at_the_same_price_is_a_change_until_reviewed(
    owner: TestClient, set_marketplace: Callable[..., None]
) -> None:
    # 2 kg became 1 kg for the same $27.80: twice the price per kg
    added = add(owner, "Aegean Imports Wholesale", "Feta")
    item_id = added["added_items"][0]["id"]
    set_marketplace(
        "feta-2kg", "aegean-imports", pack_description="1 kg tub", pack_size_base_unit=1000
    )
    (change,) = owner.get(CHANGES).json()
    assert (change["kind"], change["can_update"], change["update_refused_reason"]) == (
        "mass",
        True,
        None,
    )
    assert Decimal(change["my_pack_size_base_unit"]) == Decimal(2000)
    assert Decimal(change["marketplace_pack_size_base_unit"]) == Decimal(1000)
    # Keeping my price also remembers the new pack, so the change does not come back
    owner.post(f"{CHANGES}/dismiss", json={"vendor_item_ids": [item_id]})
    assert owner.get(CHANGES).json() == []


def test_update_is_refused_when_the_product_is_now_sold_by_count(
    owner: TestClient, set_marketplace: Callable[..., None]
) -> None:
    added = add(owner, "Aegean Imports Wholesale", "Feta")
    item_id = added["added_items"][0]["id"]
    set_marketplace(
        "feta-2kg",
        "aegean-imports",
        kind="count",
        pack_description="Case of 12",
        pack_size_base_unit=12,
    )
    (change,) = owner.get(CHANGES).json()
    assert change["can_update"] is False
    response = owner.post(f"{CHANGES}/update", json={"vendor_item_ids": [item_id]})
    assert response.status_code == 422
    assert response.json()["detail"] == (
        "Greek PDO feta, barrel-aged is now sold by count, but your ingredient is measured by "
        "weight. Keep your price instead."
    )
    # Nothing changed: the weighed item keeps its 2 kg pack
    assert Decimal(my_item(owner, added["vendor"]["id"])["pack_size_base_unit"]) == Decimal(2000)
