# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #205: a user who belongs to several restaurants picks the
session's current restaurant (PUT /api/auth/current-restaurant), through the real API."""

from collections.abc import Callable
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.core.config import get_settings
from app.modules.auth import service
from tests.conftest import TEST_PASSWORD, signup_payload
from tests.integration.helpers import add_membership, add_restaurant

ClientFactory = Callable[[], TestClient]
EMAIL = "john@example.com"


def pick(client: TestClient, restaurant_id: str) -> Any:
    return client.put("/api/auth/current-restaurant", json={"restaurant_id": restaurant_id})


@pytest.fixture
def john(make_client: ClientFactory, migrated_engine: Engine) -> dict[str, Any]:
    """John owns Mykonos Grill (his first membership) and is kitchen manager at Athens Taverna."""
    response = make_client().post("/api/auth/signup", json=signup_payload(EMAIL))
    assert response.status_code == 201, response.text
    user_id = response.json()["user_id"]
    # Separate transactions: created_at is the transaction's start time, and the oldest
    # membership has to be unambiguous.
    with migrated_engine.begin() as connection:
        mykonos = add_restaurant(connection, "Mykonos Grill")
        add_membership(connection, mykonos, user_id)
    with migrated_engine.begin() as connection:
        athens = add_restaurant(connection, "Athens Taverna")
        add_membership(connection, athens, user_id, "kitchen_manager")
    return {"user_id": user_id, "mykonos": str(mykonos), "athens": str(athens)}


def log_in(client: TestClient) -> Any:
    response = client.post("/api/auth/login", json={"email": EMAIL, "password": TEST_PASSWORD})
    assert response.status_code == 200, response.text
    return response.json()


def test_login_starts_in_the_oldest_restaurant_and_lists_them_all(
    make_client: ClientFactory, john: dict[str, Any]
) -> None:
    client = make_client()

    login = log_in(client)

    assert (login["restaurant_id"], login["role"]) == (john["mykonos"], "owner")
    me = client.get("/api/auth/me").json()
    assert me["restaurant_name"] == "Mykonos Grill"
    assert me["restaurants"] == [
        {"restaurant_id": john["mykonos"], "restaurant_name": "Mykonos Grill", "role": "owner"},
        {
            "restaurant_id": john["athens"],
            "restaurant_name": "Athens Taverna",
            "role": "kitchen_manager",
        },
    ]


def test_switching_changes_the_restaurant_and_role_of_every_request(
    make_client: ClientFactory, john: dict[str, Any]
) -> None:
    client = make_client()
    log_in(client)

    response = pick(client, john["athens"])

    assert response.status_code == 200, response.text
    assert (response.json()["restaurant_id"], response.json()["role"]) == (
        john["athens"],
        "kitchen_manager",
    )
    assert client.get("/api/restaurant").json()["name"] == "Athens Taverna"
    assert pick(client, john["mykonos"]).status_code == 200
    assert client.get("/api/restaurant").json()["name"] == "Mykonos Grill"


def test_kitchen_manager_role_is_refused_owner_routes_after_switching(
    make_client: ClientFactory, john: dict[str, Any]
) -> None:
    client = make_client()
    log_in(client)
    assert pick(client, john["athens"]).status_code == 200

    response = client.post("/api/invites", json={"email": "marco@example.com"})

    assert response.status_code == 403


def test_a_restaurant_the_user_does_not_belong_to_cannot_be_picked(
    make_client: ClientFactory, migrated_engine: Engine, john: dict[str, Any]
) -> None:
    with migrated_engine.begin() as connection:
        someone_elses = str(add_restaurant(connection, "Someone else's bistro"))
    client = make_client()
    log_in(client)

    for restaurant_id in (someone_elses, str(uuid4())):
        response = pick(client, restaurant_id)
        assert response.status_code == 404
        assert response.json() == {"detail": "Restaurant not found."}
    # The session keeps its restaurant.
    assert client.get("/api/restaurant").json()["name"] == "Mykonos Grill"


def test_switching_revokes_the_previous_session_token(
    make_client: ClientFactory, john: dict[str, Any]
) -> None:
    client = make_client()
    log_in(client)
    cookie_name = get_settings().session_cookie_name
    old_token = client.cookies[cookie_name]

    assert pick(client, john["athens"]).status_code == 200

    replay = make_client()
    replay.cookies.set(cookie_name, old_token)
    assert replay.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me").status_code == 200


def test_switch_fails_closed_when_revocation_cannot_be_saved(
    make_client: ClientFactory, john: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    client = make_client()
    log_in(client)
    cookie_name = get_settings().session_cookie_name
    old_token = client.cookies[cookie_name]

    def fail_revocation(*_args: object, **_kwargs: object) -> None:
        raise service.AuthStorageError

    monkeypatch.setattr(service, "revoke_session", fail_revocation)
    response = pick(client, john["athens"])

    assert response.status_code == 500
    assert "set-cookie" not in response.headers
    assert client.cookies[cookie_name] == old_token
    assert client.get("/api/auth/me").json()["restaurant_id"] == john["mykonos"]


def test_picking_a_restaurant_needs_a_session(
    make_client: ClientFactory, john: dict[str, Any]
) -> None:
    assert pick(make_client(), john["mykonos"]).status_code == 401
