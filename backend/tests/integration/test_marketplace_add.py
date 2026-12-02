# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Add to my vendors, through the API on the real seed (issue #186)."""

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


class Kitchen:
    """A signed-in owner in Boca Raton with a few ingredients, and the marketplace they see."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        self.ingredients = {
            name: self.create("/api/ingredients", {"name": name, "base_unit": unit})["id"]
            for name, unit in [("Feta", "g"), ("Olive oil", "ml"), ("Pita", "each")]
        }
        self.vendors = {v["name"]: v for v in client.get("/api/marketplace/vendors").json()}

    def create(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        response = self.client.post(path, json=body)
        assert response.status_code == 201, response.text
        created: dict[str, Any] = response.json()
        return created

    def vendor_id(self, name: str) -> str:
        vendor_id: str = self.vendors[name]["id"]
        return vendor_id

    def product_id(self, vendor: str, ingredient_name: str) -> str:
        products = self.vendors[vendor]["products"]
        product_id: str = next(p["id"] for p in products if p["ingredient_name"] == ingredient_name)
        return product_id

    def add(self, vendor: str, *choices: tuple[str, str | None]) -> Any:
        """choices: (marketplace ingredient name, my ingredient name, or None for a new one)."""
        body = {
            "products": [
                {"marketplace_product_id": self.product_id(vendor, product)}
                | ({"ingredient_id": self.ingredients[mine]} if mine is not None else {})
                for product, mine in choices
            ]
        }
        return self.client.post(f"/api/marketplace/vendors/{self.vendor_id(vendor)}/add", json=body)

    def ingredients_named(self, name: str) -> list[dict[str, Any]]:
        found = self.client.get("/api/ingredients", params={"q": name}).json()
        return [i for i in found if i["name"].lower() == name.lower()]


@pytest.fixture
def kitchen(make_client: ClientFactory, sign_up_owner: SignUp) -> Kitchen:
    client = make_client()
    sign_up_owner(client, "owner@mykonos.example")
    assert client.put("/api/restaurant/address", json=BOCA).status_code == 200
    return Kitchen(client)


def test_add_copies_the_vendor_and_the_chosen_products(kitchen: Kitchen) -> None:
    response = kitchen.add("Aegean Imports Wholesale", ("Feta", "Feta"), ("Olive oil", "Olive oil"))
    assert response.status_code == 200, response.text
    body = response.json()
    vendor = body["vendor"]
    assert body["created_vendor"] is True
    assert (vendor["name"], vendor["source"]) == ("Aegean Imports Wholesale", "marketplace")
    assert vendor["marketplace_vendor_id"] == kitchen.vendor_id("Aegean Imports Wholesale")
    assert vendor["delivery_weekdays"] == [0, 2, 4]
    assert Decimal(vendor["order_minimum_amount"]) == Decimal(250)
    assert vendor["order_cutoff_time"] is None  # Marco fills it in himself
    feta = next(i for i in body["added_items"] if i["ingredient_id"] == kitchen.ingredients["Feta"])
    assert feta["pack_description"] == "2 kg tub"
    assert (Decimal(feta["pack_size_base_unit"]), Decimal(feta["price_per_pack"])) == (
        Decimal(2000),
        Decimal("27.80"),
    )
    assert feta["is_preferred"] is True  # Feta had no preferred vendor yet
    assert feta["marketplace_product_id"] == kitchen.product_id("Aegean Imports Wholesale", "Feta")

    mine = kitchen.client.get("/api/vendors").json()
    assert [v["id"] for v in mine] == [vendor["id"]]
    listed = kitchen.client.get("/api/marketplace/vendors").json()
    aegean = next(v for v in listed if v["name"] == "Aegean Imports Wholesale")
    assert aegean["my_vendor_id"] == vendor["id"]


def test_adding_again_fills_the_existing_copy(kitchen: Kitchen) -> None:
    first = kitchen.add("Aegean Imports Wholesale", ("Feta", "Feta")).json()
    again = kitchen.add("Aegean Imports Wholesale", ("Feta", "Feta"), ("Pita", "Pita"))
    assert again.status_code == 200, again.text
    body = again.json()
    assert body["created_vendor"] is False
    assert body["vendor"]["id"] == first["vendor"]["id"]
    assert [i["ingredient_id"] for i in body["added_items"]] == [kitchen.ingredients["Pita"]]
    assert body["already_added_product_ids"] == [
        kitchen.product_id("Aegean Imports Wholesale", "Feta")
    ]
    assert len(kitchen.client.get("/api/vendors").json()) == 1


def test_an_existing_preferred_vendor_is_kept(kitchen: Kitchen) -> None:
    kitchen.add("Biscayne Kitchen Supply", ("Feta", "Feta"))
    second = kitchen.add("Aegean Imports Wholesale", ("Feta", "Feta")).json()
    assert second["added_items"][0]["is_preferred"] is False


def test_the_price_seen_is_remembered(kitchen: Kitchen, migrated_engine: Engine) -> None:
    item = kitchen.add("Aegean Imports Wholesale", ("Feta", "Feta")).json()["added_items"][0]
    with migrated_engine.connect() as db:
        seen = db.execute(
            text("SELECT marketplace_price_seen FROM vendor_items WHERE id = :id"),
            {"id": item["id"]},
        ).scalar_one()
    assert seen == Decimal("27.80")


def test_units_must_match(kitchen: Kitchen) -> None:
    response = kitchen.add("Aegean Imports Wholesale", ("Feta", "Olive oil"))
    assert response.status_code == 422
    assert response.json()["detail"] == (
        "Greek PDO feta, barrel-aged is sold by weight, but Olive oil is measured by volume. "
        "Choose an ingredient measured the same way."
    )
    assert kitchen.client.get("/api/vendors").json() == []  # nothing was saved


def test_one_item_per_ingredient_per_vendor(kitchen: Kitchen) -> None:
    kitchen.add("Aegean Imports Wholesale", ("Greek yogurt", "Feta"))
    response = kitchen.add("Aegean Imports Wholesale", ("Feta", "Feta"))
    assert response.status_code == 409
    assert response.json()["detail"] == ("Aegean Imports Wholesale already has a product for Feta.")


def test_bad_choices_are_refused(kitchen: Kitchen) -> None:
    aegean = kitchen.vendor_id("Aegean Imports Wholesale")
    feta = kitchen.product_id("Aegean Imports Wholesale", "Feta")
    biscayne_feta = kitchen.product_id("Biscayne Kitchen Supply", "Feta")
    path = f"/api/marketplace/vendors/{aegean}/add"
    cases = [
        ({"products": []}, "products: List should have at least 1 item after validation, not 0"),
        (
            {
                "products": [
                    {"marketplace_product_id": biscayne_feta, "ingredient_id": str(uuid.uuid4())}
                ]
            },
            "Aegean Imports Wholesale does not sell one of the chosen products.",
        ),
        (
            {"products": [{"marketplace_product_id": feta, "ingredient_id": str(uuid.uuid4())}]},
            "Choose one of your ingredients for Greek PDO feta, barrel-aged.",
        ),
    ]
    for body, detail in cases:
        response = kitchen.client.post(path, json=body)
        assert response.status_code == 422, body
        assert response.json()["detail"] == detail


def test_another_restaurants_ingredient_cannot_be_used(
    kitchen: Kitchen, make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    other = make_client()
    sign_up_owner(other, "owner@other.example")
    other.put("/api/restaurant/address", json=BOCA)
    theirs = Kitchen(other)
    kitchen.ingredients["Their feta"] = theirs.ingredients["Feta"]
    response = kitchen.add("Aegean Imports Wholesale", ("Feta", "Their feta"))
    assert response.status_code == 422


def test_vendors_outside_the_area_cannot_be_added(
    kitchen: Kitchen, migrated_engine: Engine
) -> None:
    with migrated_engine.connect() as db:
        everglades = db.execute(
            text("SELECT id FROM marketplace_vendors WHERE slug = 'everglades-dairy'")
        ).scalar_one()
    response = kitchen.client.post(
        f"/api/marketplace/vendors/{everglades}/add",
        json={
            "products": [
                {"marketplace_product_id": str(uuid.uuid4()), "ingredient_id": str(uuid.uuid4())}
            ]
        },
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "This vendor is not in the marketplace for your area."


def test_adding_needs_an_address(make_client: ClientFactory, sign_up_owner: SignUp) -> None:
    owner = make_client()
    sign_up_owner(owner, "owner@mykonos.example")
    body = {
        "products": [
            {"marketplace_product_id": str(uuid.uuid4()), "ingredient_id": str(uuid.uuid4())}
        ]
    }
    response = owner.post(f"/api/marketplace/vendors/{uuid.uuid4()}/add", json=body)
    assert response.status_code == 409


def test_a_new_ingredient_is_added_with_the_vendor(kitchen: Kitchen) -> None:
    response = kitchen.add("Aegean Imports Wholesale", ("Kalamata olives", None))
    assert response.status_code == 200, response.text
    [olives] = kitchen.ingredients_named("Kalamata olives")
    assert (olives["kind"], olives["base_unit"]) == ("mass", "g")
    [item] = response.json()["added_items"]
    assert item["ingredient_id"] == olives["id"]
    assert item["is_preferred"] is True


def test_a_failed_add_leaves_no_new_ingredient(kitchen: Kitchen) -> None:
    # The olives' new ingredient is added first, then the feta choice is refused
    response = kitchen.add(
        "Aegean Imports Wholesale", ("Kalamata olives", None), ("Feta", "Olive oil")
    )
    assert response.status_code == 422
    assert kitchen.ingredients_named("Kalamata olives") == []
    # Trying again does not run into a half-saved ingredient
    again = kitchen.add("Aegean Imports Wholesale", ("Kalamata olives", None))
    assert again.status_code == 200, again.text
    assert len(kitchen.ingredients_named("Kalamata olives")) == 1


def test_a_conflict_while_copying_drops_the_new_ingredient(kitchen: Kitchen) -> None:
    kitchen.add("Aegean Imports Wholesale", ("Greek yogurt", "Feta"))
    # Saving the copy fails (the vendor already has a product for Feta) after the grape
    # leaves' ingredient was added in the same transaction
    response = kitchen.add("Aegean Imports Wholesale", ("Grape leaves", None), ("Feta", "Feta"))
    assert response.status_code == 409
    assert kitchen.ingredients_named("Grape leaves") == []


def test_a_new_ingredient_reuses_one_with_the_same_name(kitchen: Kitchen) -> None:
    response = kitchen.add("Aegean Imports Wholesale", ("Feta", None))
    assert response.status_code == 200, response.text
    assert response.json()["added_items"][0]["ingredient_id"] == kitchen.ingredients["Feta"]
    assert len(kitchen.ingredients_named("Feta")) == 1


def test_a_same_named_ingredient_measured_another_way_is_refused(kitchen: Kitchen) -> None:
    kitchen.create("/api/ingredients", {"name": "kalamata olives", "base_unit": "each"})
    response = kitchen.add("Aegean Imports Wholesale", ("Kalamata olives", None))
    assert response.status_code == 422
    assert response.json()["detail"] == (
        "Kalamata olives, pitted is sold by weight, but kalamata olives is measured by count. "
        "Choose an ingredient measured the same way."
    )
    assert kitchen.client.get("/api/vendors").json() == []


def test_an_archived_ingredient_is_never_linked(kitchen: Kitchen) -> None:
    archived = kitchen.create("/api/ingredients", {"name": "Kalamata olives", "base_unit": "g"})
    patched = kitchen.client.patch(f"/api/ingredients/{archived['id']}", json={"is_active": False})
    assert patched.status_code == 200, patched.text
    response = kitchen.add("Aegean Imports Wholesale", ("Kalamata olives", None))
    assert response.status_code == 422
    assert response.json()["detail"] == (
        "Your ingredient Kalamata olives is archived. Restore it first, or choose another "
        "ingredient."
    )
    assert kitchen.client.get("/api/vendors").json() == []


def test_my_ingredients_named_like_the_vendors_products(kitchen: Kitchen) -> None:
    """One request for the Add dialog instead of one search per product."""
    aegean = kitchen.vendor_id("Aegean Imports Wholesale")
    response = kitchen.client.get(f"/api/marketplace/vendors/{aegean}/my-ingredients")
    assert response.status_code == 200, response.text
    # Feta, Olive oil and Pita are all sold by Aegean; the dialog checks the kind itself
    assert [i["name"] for i in response.json()] == ["Feta", "Olive oil", "Pita"]
    biscayne = kitchen.vendor_id("Biscayne Kitchen Supply")  # sells no pita
    found = kitchen.client.get(f"/api/marketplace/vendors/{biscayne}/my-ingredients").json()
    names = [i["name"] for i in found]
    assert names == ["Feta", "Olive oil"]
