# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Restaurant creation, update, archive and member endpoints (issue #205), without a database.

The service is replaced where a test is about the HTTP layer; validation tests let the real
service refuse the request before it reaches the database.
"""

import logging
from collections.abc import Iterator
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import CurrentUser, SignedInUser, get_current_user, get_signed_in_user
from app.core.database import get_db
from app.modules.restaurants import service

PHONE = "+1 (514) 555-0100"
OWNER = CurrentUser(uuid4(), "john@example.com", uuid4(), "Mykonos Grill", "owner")
MANAGER = CurrentUser(
    uuid4(), "maria@example.com", OWNER.restaurant_id, "Mykonos Grill", "kitchen_manager"
)
NEW_USER = SignedInUser(uuid4(), "new@example.com", None, None, None)
MEMBER_ID = uuid4()

NEW_RESTAURANT = {"name": "Athens Taverna", "time_zone": "America/Toronto", "currency": "CAD"}


def restaurant(**changes: Any) -> service.Restaurant:
    values: dict[str, Any] = {
        "id": OWNER.restaurant_id,
        "name": "Mykonos Grill",
        "address": None,
        "phone_number": None,
        "time_zone": "America/Toronto",
        "currency": "CAD",
    }
    return service.Restaurant(**{**values, **changes})


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: None
    app.dependency_overrides[get_signed_in_user] = lambda: NEW_USER
    app.dependency_overrides[get_current_user] = lambda: OWNER
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def as_manager(app: FastAPI, client: TestClient) -> None:
    """Runs after client, so the kitchen manager replaces the owner it sets up."""
    app.dependency_overrides[get_current_user] = lambda: MANAGER


def test_any_signed_in_user_creates_a_restaurant(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, Any]] = []

    def create(_db: object, **kwargs: Any) -> service.Restaurant:
        calls.append(kwargs)
        return restaurant(id=uuid4(), name=kwargs["name"], phone_number=kwargs["phone_number"])

    monkeypatch.setattr(service, "create_restaurant", create)

    response = client.post("/api/restaurants", json={**NEW_RESTAURANT, "phone_number": PHONE})

    assert response.status_code == 201, response.text
    assert calls == [{"user_id": NEW_USER.user_id, **NEW_RESTAURANT, "phone_number": PHONE}]
    body = response.json()
    assert (body["name"], body["phone_number"], body["currency"]) == (
        "Athens Taverna",
        PHONE,
        "CAD",
    )


@pytest.mark.parametrize(
    ("changes", "detail"),
    [
        ({"time_zone": "Mars/Olympus"}, "time_zone: Choose a time zone like America/Toronto."),
        ({"currency": "ABC"}, "currency: Choose a currency code like CAD or USD."),
        ({"phone_number": "call me"}, "phone_number: Enter a valid phone number."),
    ],
)
def test_create_refuses_invalid_values_with_422(
    client: TestClient, changes: dict[str, str], detail: str
) -> None:
    response = client.post("/api/restaurants", json={**NEW_RESTAURANT, **changes})
    assert response.status_code == 422
    assert response.json() == {"detail": detail}


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"name": "Athens", "currency": "CAD"}, "time_zone"),
        ({"name": "Athens", "time_zone": "UTC"}, "currency"),
        ({**NEW_RESTAURANT, "currency": "CADD"}, "currency"),
        ({**NEW_RESTAURANT, "name": "  "}, "name"),
        ({**NEW_RESTAURANT, "archived_at": "2026-01-01T00:00:00Z"}, "archived_at"),
    ],
)
def test_create_refuses_a_malformed_body_with_422(
    client: TestClient, body: dict[str, str], field: str
) -> None:
    response = client.post("/api/restaurants", json=body)
    assert response.status_code == 422
    assert response.json()["detail"].startswith(f"{field}: ")


def test_a_bad_phone_number_is_never_echoed(client: TestClient) -> None:
    bad = "+1 (514) 555-0100 x" + "9" * 20
    response = client.post("/api/restaurants", json={**NEW_RESTAURANT, "phone_number": bad})
    assert response.status_code == 422
    assert "555-0100" not in response.text


def test_list_returns_the_owned_restaurants(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    users: list[UUID] = []

    def owned(_db: object, *, user_id: UUID) -> list[service.Restaurant]:
        users.append(user_id)
        return [restaurant(), restaurant(id=uuid4(), name="Athens Taverna")]

    monkeypatch.setattr(service, "list_owned_restaurants", owned)

    response = client.get("/api/restaurants")

    assert response.status_code == 200
    assert [r["name"] for r in response.json()] == ["Mykonos Grill", "Athens Taverna"]
    assert users == [NEW_USER.user_id]


def test_update_sends_only_the_fields_given(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[UUID, dict[str, Any]]] = []

    def update(_db: object, restaurant_id: UUID, changes: dict[str, Any]) -> service.Restaurant:
        calls.append((restaurant_id, changes))
        return restaurant(currency="USD")

    monkeypatch.setattr(service, "update_restaurant", update)

    response = client.patch("/api/restaurant", json={"currency": "usd", "phone_number": None})

    assert response.status_code == 200, response.text
    assert calls == [(OWNER.restaurant_id, {"currency": "usd", "phone_number": None})]
    assert response.json()["currency"] == "USD"


def test_update_refuses_removing_the_time_zone(client: TestClient) -> None:
    response = client.patch("/api/restaurant", json={"time_zone": None})
    assert response.status_code == 422
    assert response.json()["detail"].startswith("time_zone: ")


def test_archive_archives_the_current_restaurant(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    archived: list[UUID] = []
    monkeypatch.setattr(service, "archive_restaurant", lambda _db, rid: archived.append(rid))

    response = client.delete("/api/restaurant")

    assert response.status_code == 200
    assert response.json() == {"message": "Restaurant archived."}
    assert archived == [OWNER.restaurant_id]


def test_members_are_listed_without_phone_numbers(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    member = service.Member(OWNER.user_id, OWNER.email, "John", "Doe", "owner")
    monkeypatch.setattr(service, "list_members", lambda _db, _rid: [member])

    response = client.get("/api/restaurant/members")

    assert response.status_code == 200
    assert response.json() == [
        {
            "user_id": str(OWNER.user_id),
            "email": OWNER.email,
            "first_name": "John",
            "last_name": "Doe",
            "role": "owner",
        }
    ]


def test_a_member_role_is_changed_in_the_current_restaurant(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[UUID, UUID, str]] = []

    def change(_db: object, rid: UUID, uid: UUID, role: str) -> service.Member:
        calls.append((rid, uid, role))
        return service.Member(uid, "kim@example.com", None, None, role)

    monkeypatch.setattr(service, "change_member_role", change)

    response = client.patch(f"/api/restaurant/members/{MEMBER_ID}", json={"role": "owner"})

    assert response.status_code == 200, response.text
    assert calls == [(OWNER.restaurant_id, MEMBER_ID, "owner")]


def test_an_unknown_role_is_422(client: TestClient) -> None:
    response = client.patch(f"/api/restaurant/members/{MEMBER_ID}", json={"role": "admin"})
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("error", "status_code", "detail"),
    [
        (
            service.LastOwnerError(),
            409,
            "A restaurant needs at least one owner. Make someone else an owner first.",
        ),
        (service.MemberNotFoundError(), 404, "Member not found."),
        (service.RestaurantNotFoundError(), 404, "Restaurant not found."),
        (
            service.RestaurantStorageError(),
            500,
            "Could not reach the restaurant details. Try again.",
        ),
    ],
)
def test_member_errors_map_to_http(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    error: service.RestaurantError,
    status_code: int,
    detail: str,
) -> None:
    def fail(*_args: object) -> None:
        raise error

    monkeypatch.setattr(service, "change_member_role", fail)
    monkeypatch.setattr(service, "remove_member", fail)

    demote = client.patch(f"/api/restaurant/members/{MEMBER_ID}", json={"role": "kitchen_manager"})
    remove = client.delete(f"/api/restaurant/members/{MEMBER_ID}")

    for response in (demote, remove):
        assert response.status_code == status_code
        assert response.json() == {"detail": detail}


def test_a_member_is_removed_from_the_current_restaurant(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    removed: list[tuple[UUID, UUID]] = []
    monkeypatch.setattr(service, "remove_member", lambda _db, rid, uid: removed.append((rid, uid)))

    response = client.delete(f"/api/restaurant/members/{MEMBER_ID}")

    assert response.status_code == 200
    assert removed == [(OWNER.restaurant_id, MEMBER_ID)]


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("PATCH", "/api/restaurant", {"name": "Taken over"}),
        ("DELETE", "/api/restaurant", None),
        ("GET", "/api/restaurant/members", None),
        ("PATCH", f"/api/restaurant/members/{MEMBER_ID}", {"role": "owner"}),
        ("DELETE", f"/api/restaurant/members/{MEMBER_ID}", None),
    ],
)
@pytest.mark.usefixtures("as_manager")
def test_kitchen_managers_cannot_manage_the_restaurant_or_its_members(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    method: str,
    path: str,
    body: dict[str, str] | None,
) -> None:
    for name in (
        "update_restaurant",
        "archive_restaurant",
        "list_members",
        "change_member_role",
        "remove_member",
    ):
        monkeypatch.setattr(service, name, lambda *_a, **_k: pytest.fail("must not run"))

    response = client.request(method, path, json=body)

    assert response.status_code == 403
    assert response.json() == {"detail": "You do not have permission to do this."}


def test_storage_errors_are_not_logged_by_the_router(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def fail(*_args: object, **_kwargs: object) -> None:
        raise service.RestaurantStorageError from RuntimeError(f"Failing row contains ({PHONE})")

    monkeypatch.setattr(service, "update_restaurant", fail)
    caplog.set_level(logging.DEBUG)

    response = client.patch("/api/restaurant", json={"phone_number": PHONE})

    assert response.status_code == 500
    assert PHONE not in caplog.text
    assert PHONE not in response.text


def test_management_routes_need_a_session(app: FastAPI) -> None:
    with TestClient(app) as anonymous:
        assert anonymous.post("/api/restaurants", json=NEW_RESTAURANT).status_code == 401
        assert anonymous.get("/api/restaurants").status_code == 401
        assert anonymous.patch("/api/restaurant", json={"name": "x"}).status_code == 401
        assert anonymous.delete("/api/restaurant").status_code == 401
        assert anonymous.get("/api/restaurant/members").status_code == 401
