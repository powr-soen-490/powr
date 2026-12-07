# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #205: an archived restaurant stays in the database but is out of
reach through the API. It is no longer a current restaurant, can't be picked, listed or used at
login, and its invite links stop working.

The restaurant is archived directly in the database here, so these tests only cover what an
archived_at value changes. Archiving through the API is in test_restaurant_management.py.
"""

from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.core.auth import NO_RESTAURANT_ERROR
from tests.conftest import TEST_PASSWORD, signup_payload
from tests.integration.helpers import add_membership, add_restaurant

ClientFactory = Callable[[], TestClient]
SignUp = Callable[[TestClient, str], dict[str, Any]]

OWNER_EMAIL = "john@mykonos.example.com"


def archive(engine: Engine, restaurant_id: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE restaurants SET archived_at = NOW() WHERE id = :id"),
            {"id": restaurant_id},
        )


def pick(client: TestClient, restaurant_id: str) -> Any:
    return client.put("/api/auth/current-restaurant", json={"restaurant_id": restaurant_id})


def log_in(client: TestClient, email: str) -> dict[str, Any]:
    response = client.post("/api/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def create_invite(owner: TestClient, email: str) -> str:
    response = owner.post("/api/invites", json={"email": email})
    assert response.status_code == 201, response.text
    token: str = response.json()["token"]
    return token


def test_the_current_restaurant_is_refused_once_archived(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    owner = make_client()
    restaurant_id = sign_up_owner(owner, OWNER_EMAIL)["restaurant_id"]
    assert owner.get("/api/restaurant").status_code == 200

    archive(migrated_engine, restaurant_id)

    # Same session cookie as before archiving.
    for response in (
        owner.get("/api/restaurant"),
        owner.put(
            "/api/restaurant/address",
            json={
                "address_line1": "123 Main Street",
                "city": "Boca Raton",
                "region": "FL",
                "postal_code": "33431",
                "country": "US",
            },
        ),
        owner.post("/api/invites", json={"email": "marco@example.com"}),
        owner.get("/api/menu-items"),
    ):
        assert response.status_code == 403
        assert response.json() == {"detail": NO_RESTAURANT_ERROR}
    me = owner.get("/api/auth/me").json()
    assert (me["restaurant_id"], me["restaurant_name"], me["role"]) == (None, None, None)
    assert me["restaurants"] == []


def test_an_archived_restaurant_keeps_its_data(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    owner = make_client()
    body = sign_up_owner(owner, OWNER_EMAIL)
    restaurant_id = body["restaurant_id"]

    archive(migrated_engine, restaurant_id)

    with migrated_engine.connect() as connection:
        name = connection.execute(
            text("SELECT name FROM restaurants WHERE id = :id"), {"id": restaurant_id}
        ).scalar_one()
        role = connection.execute(
            text(
                "SELECT role FROM restaurant_memberships "
                "WHERE restaurant_id = :restaurant_id AND user_id = :user_id"
            ),
            {"restaurant_id": restaurant_id, "user_id": body["user_id"]},
        ).scalar_one()
    assert (name, role) == (f"Restaurant of {OWNER_EMAIL}", "owner")


def test_an_archived_restaurant_cannot_be_picked(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    owner = make_client()
    body = sign_up_owner(owner, OWNER_EMAIL)
    with migrated_engine.begin() as connection:
        second = str(add_restaurant(connection, "Athens Taverna"))
        add_membership(connection, second, body["user_id"])
    archive(migrated_engine, second)

    response = pick(owner, second)

    assert response.status_code == 404
    assert response.json() == {"detail": "Restaurant not found."}
    assert owner.get("/api/restaurant").json()["id"] == body["restaurant_id"]
    listed = [r["restaurant_id"] for r in owner.get("/api/auth/me").json()["restaurants"]]
    assert listed == [body["restaurant_id"]]


def test_login_skips_archived_restaurants(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    body = sign_up_owner(make_client(), OWNER_EMAIL)
    oldest = body["restaurant_id"]
    with migrated_engine.begin() as connection:
        newer = str(add_restaurant(connection, "Athens Taverna"))
        add_membership(connection, newer, body["user_id"], "kitchen_manager")
    archive(migrated_engine, oldest)

    login = log_in(make_client(), OWNER_EMAIL)

    assert (login["restaurant_id"], login["role"]) == (newer, "kitchen_manager")


def test_login_without_an_active_restaurant_starts_with_none(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    archive(migrated_engine, sign_up_owner(make_client(), OWNER_EMAIL)["restaurant_id"])
    client = make_client()

    login = log_in(client, OWNER_EMAIL)

    assert (login["restaurant_id"], login["role"]) == (None, None)
    assert client.get("/api/restaurant").status_code == 403
    assert client.get("/api/auth/me").json()["restaurants"] == []


def test_a_kitchen_manager_loses_access_too(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    owner, manager = make_client(), make_client()
    restaurant_id = sign_up_owner(owner, OWNER_EMAIL)["restaurant_id"]
    manager_id = manager.post("/api/auth/signup", json=signup_payload("kim@example.com")).json()[
        "user_id"
    ]
    with migrated_engine.begin() as connection:
        add_membership(connection, restaurant_id, manager_id, "kitchen_manager")
    assert pick(manager, restaurant_id).status_code == 200

    archive(migrated_engine, restaurant_id)

    assert manager.get("/api/restaurant").status_code == 403
    assert manager.get("/api/auth/me").json()["restaurants"] == []


def test_invite_links_of_an_archived_restaurant_stop_working(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    owner, maria = make_client(), make_client()
    restaurant_id = sign_up_owner(owner, OWNER_EMAIL)["restaurant_id"]
    new_person = create_invite(owner, "marco@example.com")
    existing_account = create_invite(owner, "maria@example.com")
    maria.post("/api/auth/signup", json=signup_payload("maria@example.com"))

    archive(migrated_engine, restaurant_id)

    accepted = make_client().post(
        "/api/invites/accept",
        json={"token": new_person, "password": TEST_PASSWORD, "eula_accepted": True},
    )
    joined = maria.post("/api/invites/join", json={"token": existing_account})
    assert (accepted.status_code, joined.status_code) == (400, 400)
    assert maria.get("/api/auth/me").json()["restaurants"] == []
    with migrated_engine.connect() as connection:
        members = connection.execute(
            text("SELECT count(*) FROM restaurant_memberships WHERE restaurant_id = :id"),
            {"id": restaurant_id},
        ).scalar_one()
    assert members == 1
