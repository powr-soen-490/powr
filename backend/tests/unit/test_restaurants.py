# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Restaurant address rules and endpoints (issue #186), without a database."""

from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import CurrentUser, get_current_user
from app.core.database import get_db
from app.modules.pos import connection_service, credential_service
from app.modules.restaurants import repository, service
from app.modules.restaurants.service import Address, InvalidAddressError

OWNER = CurrentUser(uuid4(), "john@example.com", uuid4(), "Mykonos Grill", "owner")
MANAGER = CurrentUser(
    uuid4(), "maria@example.com", OWNER.restaurant_id, "Mykonos Grill", "kitchen_manager"
)

BOCA = {
    "address_line1": "123 Main Street",
    "address_line2": "Suite 4",
    "city": "Boca Raton",
    "region": "FL",
    "postal_code": "33431",
    "country": "US",
}


def address(**changes: Any) -> Address:
    values: dict[str, Any] = {
        "line1": "123 Main Street",
        "line2": None,
        "city": "Boca Raton",
        "region": "FL",
        "postal_code": "33431",
        "country": "US",
    }
    return Address(**{**values, **changes})


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("33431", "33431"),
        ("02139", "02139"),  # a leading zero is kept
        ("33431-1234", "33431"),  # ZIP+4 keeps the first 5 digits
        ("334311234", "33431"),
        (" 33431 ", "33431"),
    ],
)
def test_us_zip_codes_are_standardized(raw: str, expected: str) -> None:
    assert service.normalize_postal_code("US", raw) == expected


@pytest.mark.parametrize("raw", ["3343", "334312", "ABCDE", "33431-12", "H3A 0G4"])
def test_bad_us_zip_codes_are_refused(raw: str) -> None:
    with pytest.raises(InvalidAddressError) as error:
        service.normalize_postal_code("US", raw)
    assert error.value.field == "postal_code"


@pytest.mark.parametrize("raw", ["H3A 0G4", "h3a0g4", "H3A-0G4", " h3a 0g4 "])
def test_canadian_postal_codes_are_standardized(raw: str) -> None:
    assert service.normalize_postal_code("CA", raw) == "H3A 0G4"


@pytest.mark.parametrize(
    "raw",
    [
        "H3A 0G",  # too short
        "D3A 0G4",  # Canada Post never uses D
        "W3A 0G4",  # nor W as the first letter
        "H3O 0G4",  # nor O
        "33431",
    ],
)
def test_bad_canadian_postal_codes_are_refused(raw: str) -> None:
    with pytest.raises(InvalidAddressError):
        service.normalize_postal_code("CA", raw)


def test_check_address_standardizes_codes() -> None:
    clean = service.check_address(
        address(region="qc", country="ca", postal_code="h2x1y4", city="Montreal", line2="")
    )
    assert (clean.region, clean.country, clean.postal_code) == ("QC", "CA", "H2X 1Y4")
    assert clean.line2 is None  # an empty second line is not stored


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"country": "MX"}, "country"),
        ({"region": "QC"}, "region"),  # a province is not a US state
        ({"region": "ZZ"}, "region"),
        ({"postal_code": "1234"}, "postal_code"),
    ],
)
def test_check_address_names_the_bad_field(changes: dict[str, str], field: str) -> None:
    with pytest.raises(InvalidAddressError) as error:
        service.check_address(address(**changes))
    assert error.value.field == field
    assert str(error.value).startswith(f"{field}: ")


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: None
    app.dependency_overrides[get_current_user] = lambda: OWNER
    with TestClient(app) as test_client:
        yield test_client


def test_get_without_an_address(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    restaurant = service.Restaurant(OWNER.restaurant_id, "Mykonos Grill", None)
    monkeypatch.setattr(service, "get_restaurant", lambda *_a: restaurant)
    response = client.get("/api/restaurant")
    assert response.status_code == 200
    assert response.json() == {
        "id": str(OWNER.restaurant_id),
        "name": "Mykonos Grill",
        "address": None,
        "phone_number": None,
        "time_zone": None,
        "currency": None,
        "onboarding_completed_at": None,
        "pos_connected": False,
    }


def test_put_saves_the_address(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    saved: list[Address] = []

    def update(_db: object, restaurant_id: object, new: Address) -> service.Restaurant:
        saved.append(new)
        return service.Restaurant(OWNER.restaurant_id, "Mykonos Grill", service.check_address(new))

    monkeypatch.setattr(service, "update_address", update)
    response = client.put("/api/restaurant/address", json={**BOCA, "city": "  Boca Raton  "})
    assert response.status_code == 200, response.text
    assert response.json()["address"] == BOCA
    assert saved[0].city == "Boca Raton"  # surrounding spaces are trimmed


def test_only_the_owner_saves_the_address(
    app: FastAPI, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The address decides which vendors the whole restaurant sees, like other owner settings
    monkeypatch.setattr(service, "update_address", lambda *_a: pytest.fail("must not save"))
    app.dependency_overrides[get_current_user] = lambda: MANAGER
    assert client.put("/api/restaurant/address", json=BOCA).status_code == 403
    restaurant = service.Restaurant(OWNER.restaurant_id, "Mykonos Grill", None)
    monkeypatch.setattr(service, "get_restaurant", lambda *_a: restaurant)
    assert client.get("/api/restaurant").status_code == 200  # reading it is still fine


def test_put_reports_the_bad_field(client: TestClient) -> None:
    response = client.put("/api/restaurant/address", json={**BOCA, "postal_code": "3343"})
    assert response.status_code == 422
    assert response.json()["detail"] == "postal_code: Enter a 5-digit ZIP code, like 33431."


def test_put_needs_the_required_fields(client: TestClient) -> None:
    response = client.put("/api/restaurant/address", json={**BOCA, "city": "   "})
    assert response.status_code == 422
    assert response.json()["detail"].startswith("city: ")


def test_storage_errors_are_500(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args: object) -> None:
        raise service.RestaurantStorageError

    monkeypatch.setattr(service, "get_restaurant", fail)
    response = client.get("/api/restaurant")
    assert response.status_code == 500
    assert response.json()["detail"] == "Could not reach the restaurant details. Try again."


def test_countries_list_their_regions(client: TestClient) -> None:
    countries = {c["code"]: c for c in client.get("/api/restaurant/countries").json()}
    assert set(countries) == {"US", "CA"}
    assert {"code": "FL", "name": "Florida"} in countries["US"]["regions"]
    assert len(countries["US"]["regions"]) == 51  # 50 states and DC
    assert len(countries["CA"]["regions"]) == 13
    assert countries["CA"]["postal_label"] == "Postal code"


def _row_without_address() -> dict[str, object]:
    return {
        "id": OWNER.restaurant_id,
        "name": "Mykonos Grill",
        "country": None,
        "phone_number": None,
        "time_zone": None,
        "currency": None,
        "onboarding_completed_at": None,
    }


def test_get_restaurant_says_whether_the_pos_is_connected(monkeypatch: pytest.MonkeyPatch) -> None:
    # Every member reads it here, so the dashboard can tell example numbers from real ones
    row = _row_without_address()
    monkeypatch.setattr(repository, "get_restaurant", lambda *_a: row)
    monkeypatch.setattr(connection_service, "get_toast_connection", lambda *_a: None)
    assert service.get_restaurant(None, OWNER.restaurant_id).pos_connected is False  # type: ignore[arg-type]

    connection = {"location_id": "loc-1", "location_name": "Mykonos Grill"}
    monkeypatch.setattr(connection_service, "get_toast_connection", lambda *_a: connection)
    assert service.get_restaurant(None, OWNER.restaurant_id).pos_connected is True  # type: ignore[arg-type]


def test_pos_storage_errors_are_restaurant_storage_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args: object) -> None:
        raise credential_service.ConnectionStorageError

    row = _row_without_address()
    monkeypatch.setattr(repository, "get_restaurant", lambda *_a: row)
    monkeypatch.setattr(connection_service, "get_toast_connection", fail)
    with pytest.raises(service.RestaurantStorageError):
        service.get_restaurant(None, OWNER.restaurant_id)  # type: ignore[arg-type]
