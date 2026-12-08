# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #205: creating, listing, updating and archiving restaurants
through the real API and a real database."""

import logging
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.core.auth import FORBIDDEN_ERROR, NO_RESTAURANT_ERROR
from tests.conftest import TEST_PASSWORD, restaurant_payload, signup_payload

ClientFactory = Callable[[], TestClient]
SignUp = Callable[[TestClient, str], dict[str, Any]]

JOHN = "john@mykonos.example.com"
PHONE = "+1 (514) 555-0100"


def sign_up(client: TestClient, email: str) -> str:
    response = client.post("/api/auth/signup", json=signup_payload(email))
    assert response.status_code == 201, response.text
    user_id: str = response.json()["user_id"]
    return user_id


def create(client: TestClient, name: str, **overrides: Any) -> dict[str, Any]:
    response = client.post("/api/restaurants", json=restaurant_payload(name, **overrides))
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def pick(client: TestClient, restaurant_id: str) -> Any:
    return client.put("/api/auth/current-restaurant", json={"restaurant_id": restaurant_id})


def owned_names(client: TestClient) -> list[str]:
    response = client.get("/api/restaurants")
    assert response.status_code == 200, response.text
    return [restaurant["name"] for restaurant in response.json()]


def count_restaurants(engine: Engine) -> int:
    with engine.connect() as connection:
        count: int = connection.execute(text("SELECT count(*) FROM restaurants")).scalar_one()
    return count


def add_kitchen_manager(
    owner: TestClient, make_client: ClientFactory, email: str, restaurant_id: str
) -> TestClient:
    """Invites the email as kitchen manager; it signs up, joins and picks the restaurant."""
    invite = owner.post("/api/invites", json={"email": email})
    assert invite.status_code == 201, invite.text
    manager = make_client()
    sign_up(manager, email)
    joined = manager.post("/api/invites/join", json={"token": invite.json()["token"]})
    assert joined.status_code == 201, joined.text
    assert pick(manager, restaurant_id).status_code == 200
    return manager


def test_a_user_without_a_restaurant_creates_one_and_owns_it(
    make_client: ClientFactory,
) -> None:
    client = make_client()
    sign_up(client, JOHN)

    created = create(client, "Mykonos Grill", phone_number=PHONE, currency="cad")

    assert created["name"] == "Mykonos Grill"
    assert (created["time_zone"], created["currency"]) == ("America/Toronto", "CAD")
    assert created["phone_number"] == PHONE
    assert (created["address"], created["onboarding_completed_at"]) == (None, None)
    me = client.get("/api/auth/me").json()
    # The session keeps no current restaurant until the user picks the new one.
    assert me["restaurant_id"] is None
    assert me["restaurants"] == [
        {"restaurant_id": created["id"], "restaurant_name": "Mykonos Grill", "role": "owner"}
    ]
    assert pick(client, created["id"]).status_code == 200
    assert client.get("/api/restaurant").json() == created


def test_an_owner_creates_a_second_restaurant(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    client = make_client()
    first = sign_up_owner(client, JOHN)

    second = create(client, "Athens Taverna", time_zone="Europe/Athens", currency="EUR")

    assert owned_names(client) == [f"Restaurant of {JOHN}", "Athens Taverna"]
    # Creating does not switch the session.
    assert client.get("/api/restaurant").json()["id"] == first["restaurant_id"]
    assert pick(client, second["id"]).status_code == 200
    assert client.get("/api/restaurant").json()["currency"] == "EUR"


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"time_zone": "America/Montreal_City"}, "time_zone"),
        ({"time_zone": "EST-5"}, "time_zone"),
        ({"currency": "CDN"}, "currency"),
        ({"currency": "DOLLARS"}, "currency"),
        ({"phone_number": "not a phone"}, "phone_number"),
    ],
)
def test_invalid_values_are_refused_and_nothing_is_created(
    make_client: ClientFactory, migrated_engine: Engine, changes: dict[str, str], field: str
) -> None:
    client = make_client()
    sign_up(client, JOHN)

    response = client.post("/api/restaurants", json=restaurant_payload("Mykonos", **changes))

    assert response.status_code == 422
    assert response.json()["detail"].startswith(f"{field}: ")
    assert count_restaurants(migrated_engine) == 0
    assert client.get("/api/auth/me").json()["restaurants"] == []


def test_creating_and_listing_need_a_session(make_client: ClientFactory) -> None:
    client = make_client()
    assert client.post("/api/restaurants", json=restaurant_payload("Mykonos")).status_code == 401
    assert client.get("/api/restaurants").status_code == 401


def test_the_list_holds_only_the_users_owned_restaurants(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    john, maria = make_client(), make_client()
    johns = sign_up_owner(john, JOHN)["restaurant_id"]
    sign_up_owner(maria, "maria@athens.example.com")
    # John also works at Maria's restaurant, as kitchen manager.
    marias = maria.get("/api/restaurant").json()["id"]
    invite = maria.post("/api/invites", json={"email": JOHN}).json()["token"]
    assert john.post("/api/invites/join", json={"token": invite}).status_code == 201

    assert [r["id"] for r in john.get("/api/restaurants").json()] == [johns]
    assert owned_names(maria) == ["Restaurant of maria@athens.example.com"]
    roles = {r["restaurant_id"]: r["role"] for r in john.get("/api/auth/me").json()["restaurants"]}
    assert roles == {johns: "owner", marias: "kitchen_manager"}


def test_an_owner_updates_the_current_restaurant(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    client = make_client()
    sign_up_owner(client, JOHN)

    response = client.patch(
        "/api/restaurant",
        json={"name": "Mykonos Grill", "currency": "usd", "phone_number": PHONE},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["name"], body["currency"], body["phone_number"]) == (
        "Mykonos Grill",
        "USD",
        PHONE,
    )
    assert body["time_zone"] == "America/Toronto"  # not sent, so unchanged
    assert client.get("/api/restaurant").json() == body
    assert owned_names(client) == ["Mykonos Grill"]
    assert client.get("/api/auth/me").json()["restaurant_name"] == "Mykonos Grill"

    cleared = client.patch("/api/restaurant", json={"phone_number": None}).json()
    assert cleared["phone_number"] is None


def test_a_bad_update_changes_nothing(make_client: ClientFactory, sign_up_owner: SignUp) -> None:
    client = make_client()
    sign_up_owner(client, JOHN)
    before = client.get("/api/restaurant").json()

    for body in (
        {"name": "Renamed", "time_zone": "Nowhere/Land"},
        {"currency": "XXX"},
        {"time_zone": None},
        {"archived_at": "2026-01-01T00:00:00Z"},
    ):
        assert client.patch("/api/restaurant", json=body).status_code == 422

    assert client.get("/api/restaurant").json() == before


def test_kitchen_managers_cannot_update_or_archive(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    owner = make_client()
    restaurant_id = sign_up_owner(owner, JOHN)["restaurant_id"]
    manager = add_kitchen_manager(owner, make_client, "kim@example.com", restaurant_id)

    for response in (
        manager.patch("/api/restaurant", json={"name": "Kim's place"}),
        manager.delete("/api/restaurant"),
    ):
        assert response.status_code == 403
        assert response.json() == {"detail": FORBIDDEN_ERROR}
    assert manager.get("/api/restaurant").json()["name"] == f"Restaurant of {JOHN}"
    assert manager.get("/api/restaurants").json() == []  # owns nothing


def test_archiving_keeps_the_data_and_hides_the_restaurant(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    client = make_client()
    restaurant_id = sign_up_owner(client, JOHN)["restaurant_id"]
    second = create(client, "Athens Taverna")
    client.put(
        "/api/restaurant/address",
        json={
            "address_line1": "123 Main Street",
            "city": "Boca Raton",
            "region": "FL",
            "postal_code": "33431",
            "country": "US",
        },
    )

    response = client.delete("/api/restaurant")

    assert response.status_code == 200
    assert response.json() == {"message": "Restaurant archived."}
    with migrated_engine.connect() as connection:
        row = connection.execute(
            text("SELECT name, city, archived_at FROM restaurants WHERE id = :id"),
            {"id": restaurant_id},
        ).one()
    assert (row.name, row.city) == (f"Restaurant of {JOHN}", "Boca Raton")
    assert row.archived_at is not None
    # Gone from the list, from /me and as the current restaurant; the other one stays.
    assert owned_names(client) == ["Athens Taverna"]
    me = client.get("/api/auth/me").json()
    assert me["restaurant_id"] is None
    assert [r["restaurant_id"] for r in me["restaurants"]] == [second["id"]]
    for refused in (client.get("/api/restaurant"), client.delete("/api/restaurant")):
        assert refused.status_code == 403
        assert refused.json() == {"detail": NO_RESTAURANT_ERROR}
    assert pick(client, restaurant_id).status_code == 404
    login = make_client().post("/api/auth/login", json={"email": JOHN, "password": TEST_PASSWORD})
    assert login.json()["restaurant_id"] == second["id"]


def test_archiving_one_restaurant_leaves_the_others_alone(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    john, maria = make_client(), make_client()
    sign_up_owner(john, JOHN)
    marias = sign_up_owner(maria, "maria@athens.example.com")["restaurant_id"]

    assert john.delete("/api/restaurant").status_code == 200

    assert maria.get("/api/restaurant").json()["id"] == marias
    assert owned_names(maria) == ["Restaurant of maria@athens.example.com"]


def test_phone_numbers_stay_out_of_the_logs(
    make_client: ClientFactory, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    client = make_client()
    sign_up(client, JOHN)

    created = create(client, "Mykonos Grill", phone_number=PHONE)
    pick(client, created["id"])
    client.patch("/api/restaurant", json={"phone_number": "+1 514 555 0199"})
    refused = client.patch("/api/restaurant", json={"phone_number": "514 555 0100 or 0199"})

    assert refused.status_code == 422
    assert "0100" not in refused.text
    assert "Restaurant created" in caplog.text
    for number in (PHONE, "+1 514 555 0199", "514 555 0100 or 0199", "555-0100"):
        assert number not in caplog.text
