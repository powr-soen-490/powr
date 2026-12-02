# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Marketplace rules and endpoints (issue #186), without a database."""

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import CurrentUser, get_current_user
from app.core.database import get_db
from app.modules.marketplace import repository, service
from app.modules.restaurants import service as restaurants_service
from app.modules.vendors import service as vendors_service
from app.modules.vendors.models import Vendor

OWNER = CurrentUser(uuid4(), "john@example.com", uuid4(), "Mykonos Grill", "owner")
NOW = datetime(2026, 12, 1, 12, tzinfo=UTC)
BOCA = restaurants_service.Address("1 Main St", None, "Boca Raton", "FL", "33431", "US")


@pytest.mark.parametrize(
    ("price", "size", "kind", "expected"),
    [
        ("69.00", "6000", "mass", "11.5"),  # case of 6 x 1 kg -> per kg
        ("36.00", "3000", "volume", "12"),  # 3 L tin -> per L
        ("8.40", "24", "count", "0.35"),  # pack of 24 -> each
    ],
)
def test_price_per_unit(price: str, size: str, kind: str, expected: str) -> None:
    exact = service.price_per_unit(Decimal(price), Decimal(size), kind)
    assert exact == Decimal(expected)


def test_prices_are_shown_to_the_cent() -> None:
    # 55.00 for 25 lb of tomatoes is 4.850... per kg
    exact = service.price_per_unit(Decimal("55.00"), Decimal("11339.8093"), "mass")
    assert service.to_cents(exact) == Decimal("4.85")
    assert service.to_cents(Decimal("0.125")) == Decimal("0.13")  # half up, not to even


def test_a_price_is_stale_after_30_days() -> None:
    assert not service.is_stale(NOW - timedelta(days=30), NOW)
    assert service.is_stale(NOW - timedelta(days=30, seconds=1), NOW)


def product_row(**changes: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": uuid4(),
        "marketplace_vendor_id": uuid4(),
        "ingredient_name": "Feta",
        "product_name": "Feta in brine",
        "kind": "mass",
        "pack_description": "4 kg pail",
        "pack_size_base_unit": Decimal(4000),
        "price_per_pack": Decimal("50.00"),
        "price_source": "Sample data",
        "price_updated_at": NOW - timedelta(days=2),
        "vendor_name": "Palm Beach Fresh & Dairy",
        "vendor_city": "West Palm Beach",
        "vendor_delivery_weekdays": [1, 3, 5],
        "vendor_order_minimum_amount": Decimal("100.00"),
    }
    return {**row, **changes}


def reference_row(**changes: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": uuid4(),
        "ingredient_name": "Feta",
        "description": "Reference feta",
        "kind": "mass",
        "pack_description": "1 kg",
        "pack_size_base_unit": Decimal(1000),
        "price_low": Decimal("10.00"),
        "price_high": Decimal("12.00"),
        "market_name": "Miami Terminal Market",
        "source": "USDA AMS Market News, report X",
        "reported_on": date(2026, 10, 1),
    }
    return {**row, **changes}


@pytest.fixture
def boca(monkeypatch: pytest.MonkeyPatch) -> dict[UUID, UUID]:
    """A restaurant in Boca Raton; the returned dict maps marketplace vendor -> own copy."""
    copies: dict[UUID, UUID] = {}
    restaurant = restaurants_service.Restaurant(OWNER.restaurant_id, "Mykonos Grill", BOCA)
    monkeypatch.setattr(restaurants_service, "get_restaurant", lambda *_a: restaurant)

    def my_vendors(*_args: object) -> list[Vendor]:
        return [
            Vendor(
                id=own,
                restaurant_id=OWNER.restaurant_id,
                name="Copy",
                marketplace_vendor_id=marketplace,
            )
            for marketplace, own in copies.items()
        ]

    monkeypatch.setattr(vendors_service, "list_vendors", my_vendors)
    return copies


def test_compare_puts_the_cheapest_per_unit_first(
    boca: dict[UUID, UUID], monkeypatch: pytest.MonkeyPatch
) -> None:
    aegean = product_row(vendor_name="Aegean", pack_size_base_unit=Decimal(2000))  # 25.00/kg
    biscayne = product_row(vendor_name="Biscayne", price_per_pack=Decimal("46.00"))  # 11.50/kg
    eggs = product_row(kind="count", pack_size_base_unit=Decimal(180), vendor_name="A")
    boca[biscayne["marketplace_vendor_id"]] = own = uuid4()
    monkeypatch.setattr(repository, "search_products", lambda *_a, **_k: [aegean, biscayne, eggs])
    monkeypatch.setattr(repository, "search_reference_prices", lambda *_a, **_k: [reference_row()])

    rows = service.compare_prices(None, OWNER.restaurant_id, " feta ", now=NOW)  # type: ignore[arg-type]

    assert [(r.unit, r.price_per_unit) for r in rows] == [
        ("each", Decimal("0.28")),  # other units are kept apart
        ("kg", Decimal("10.00")),
        ("kg", Decimal("11.50")),
        ("kg", Decimal("25.00")),
    ]
    reference = rows[1]
    assert (reference.type, reference.vendor, reference.price_per_unit_high) == (
        "reference",
        None,
        Decimal("12.00"),
    )
    assert reference.is_stale  # reported two months before NOW
    assert rows[2].vendor is not None and rows[2].vendor.my_vendor_id == own
    assert rows[3].vendor is not None and rows[3].vendor.my_vendor_id is None


def test_compare_needs_an_address(monkeypatch: pytest.MonkeyPatch) -> None:
    restaurant = restaurants_service.Restaurant(OWNER.restaurant_id, "Mykonos Grill", None)
    monkeypatch.setattr(restaurants_service, "get_restaurant", lambda *_a: restaurant)
    with pytest.raises(service.AddressRequiredError):
        service.compare_prices(None, OWNER.restaurant_id, "feta")  # type: ignore[arg-type]


@pytest.fixture
def client(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setattr("app.core.feature_flags.is_feature_enabled", lambda _flag, _settings: True)
    app.dependency_overrides[get_db] = lambda: None
    app.dependency_overrides[get_current_user] = lambda: OWNER
    with TestClient(app) as test_client:
        yield test_client


def test_endpoints_explain_a_missing_address(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_address(*_args: object, **_kwargs: object) -> None:
        raise service.AddressRequiredError

    monkeypatch.setattr(service, "browse_vendors", no_address)
    monkeypatch.setattr(service, "compare_prices", no_address)
    for response in (
        client.get("/api/marketplace/vendors"),
        client.get("/api/marketplace/products", params={"q": "feta"}),
    ):
        assert response.status_code == 409
        assert response.json()["detail"] == (
            "Add your restaurant's address in Settings to see vendors near you."
        )


@pytest.mark.parametrize("params", [{}, {"q": ""}, {"q": "   "}, {"q": "x" * 101}])
def test_compare_needs_a_search(client: TestClient, params: dict[str, str]) -> None:
    assert client.get("/api/marketplace/products", params=params).status_code == 422


def test_compare_returns_rows(
    client: TestClient, boca: dict[UUID, UUID], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(repository, "search_products", lambda *_a, **_k: [product_row()])
    monkeypatch.setattr(repository, "search_reference_prices", lambda *_a, **_k: [])
    rows = client.get("/api/marketplace/products", params={"q": "feta"}).json()
    assert len(rows) == 1
    assert (rows[0]["type"], rows[0]["unit"], rows[0]["price_per_unit"]) == (
        "quote",
        "kg",
        "12.50",
    )
    assert rows[0]["vendor"]["delivery_weekdays"] == [1, 3, 5]


def test_storage_errors_are_500(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_args: object, **_kwargs: object) -> None:
        raise service.MarketplaceStorageError

    monkeypatch.setattr(service, "browse_vendors", broken)
    response = client.get("/api/marketplace/vendors")
    assert response.status_code == 500
    assert response.json()["detail"] == "Could not load the marketplace. Try again."


def test_marketplace_is_hidden_when_the_flag_is_off(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.core.feature_flags.is_feature_enabled", lambda _flag, _s: False)
    assert client.get("/api/marketplace/vendors").status_code == 404
