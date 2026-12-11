# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #205: an existing account accepts an invite to another
restaurant (POST /api/invites/join), through the real API and a real database."""

from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tests.conftest import signup_payload
from tests.integration.helpers import add_membership

ClientFactory = Callable[[], TestClient]
SignUp = Callable[[TestClient, str], dict[str, Any]]

OWNER_EMAIL = "john@mykonos.example.com"
MARIA = "maria@athens.example.com"
INVALID_JOIN_ERROR = (
    "This invite link is invalid, expired, already used or was sent to another email."
)


def join(client: TestClient, token: str) -> Any:
    return client.post("/api/invites/join", json={"token": token})


def is_accepted(engine: Engine, invite_id: str) -> bool:
    with engine.connect() as connection:
        accepted_at = connection.execute(
            text("SELECT accepted_at FROM invites WHERE id = :id"), {"id": invite_id}
        ).scalar_one()
    return accepted_at is not None


def test_an_owner_joins_a_second_restaurant_as_kitchen_manager(
    make_client: ClientFactory,
    sign_up_owner: SignUp,
    approved_invite: Callable[[TestClient, str], dict[str, Any]],
) -> None:
    john, maria = make_client(), make_client()
    mykonos = sign_up_owner(john, OWNER_EMAIL)["restaurant_id"]
    athens = sign_up_owner(maria, MARIA)["restaurant_id"]
    invite = approved_invite(john, MARIA)

    response = join(maria, invite["token"])

    assert response.status_code == 201, response.text
    assert response.json()["restaurant_id"] == mykonos
    assert response.json()["role"] == "kitchen_manager"
    # The session stays in Maria's own restaurant until she switches.
    assert maria.get("/api/restaurant").json()["id"] == athens
    roles = {r["restaurant_id"]: r["role"] for r in maria.get("/api/auth/me").json()["restaurants"]}
    assert roles == {athens: "owner", mykonos: "kitchen_manager"}

    switch = maria.put("/api/auth/current-restaurant", json={"restaurant_id": mykonos})
    assert switch.status_code == 200
    assert maria.post("/api/invites", json={"email": "x@example.com"}).status_code == 403
    maria.put("/api/auth/current-restaurant", json={"restaurant_id": athens})
    assert maria.post("/api/invites", json={"email": "x@example.com"}).status_code == 201


def test_a_user_without_a_restaurant_joins_and_picks_it(
    make_client: ClientFactory,
    sign_up_owner: SignUp,
    approved_invite: Callable[[TestClient, str], dict[str, Any]],
) -> None:
    john = make_client()
    mykonos = sign_up_owner(john, OWNER_EMAIL)["restaurant_id"]
    invite = approved_invite(john, MARIA)
    maria = make_client()
    assert maria.post("/api/auth/signup", json=signup_payload(MARIA)).status_code == 201

    assert join(maria, invite["token"]).status_code == 201

    switch = maria.put("/api/auth/current-restaurant", json={"restaurant_id": mykonos})
    assert switch.status_code == 200
    assert maria.get("/api/restaurant").json()["id"] == mykonos


def test_the_public_accept_tells_an_existing_account_to_log_in_and_keeps_the_link(
    make_client: ClientFactory,
    sign_up_owner: SignUp,
    migrated_engine: Engine,
    approved_invite: Callable[[TestClient, str], dict[str, Any]],
) -> None:
    john, maria = make_client(), make_client()
    sign_up_owner(john, OWNER_EMAIL)
    sign_up_owner(maria, MARIA)
    invite = approved_invite(john, MARIA)

    accept = make_client().post(
        "/api/invites/accept",
        json={"token": invite["token"], "password": "An0ther!Password", "eula_accepted": True},
    )

    assert accept.status_code == 409
    assert "Log in to accept the invite" in accept.json()["detail"]
    assert not is_accepted(migrated_engine, invite["invite_id"])
    assert join(maria, invite["token"]).status_code == 201


def test_an_invite_sent_to_another_email_cannot_be_used_to_join(
    make_client: ClientFactory,
    sign_up_owner: SignUp,
    migrated_engine: Engine,
    approved_invite: Callable[[TestClient, str], dict[str, Any]],
) -> None:
    john, maria = make_client(), make_client()
    sign_up_owner(john, OWNER_EMAIL)
    sign_up_owner(maria, MARIA)
    invite = approved_invite(john, "marco@mykonos.example.com")

    response = join(maria, invite["token"])

    assert response.status_code == 400
    assert response.json() == {"detail": INVALID_JOIN_ERROR}
    # Marco's link still works for Marco.
    assert not is_accepted(migrated_engine, invite["invite_id"])


def test_a_join_link_works_only_once(
    make_client: ClientFactory,
    sign_up_owner: SignUp,
    approved_invite: Callable[[TestClient, str], dict[str, Any]],
) -> None:
    john, maria = make_client(), make_client()
    sign_up_owner(john, OWNER_EMAIL)
    sign_up_owner(maria, MARIA)
    invite = approved_invite(john, MARIA)

    assert join(maria, invite["token"]).status_code == 201
    assert join(maria, invite["token"]).status_code == 400


def test_joining_a_restaurant_the_user_already_belongs_to_keeps_the_link(
    make_client: ClientFactory,
    sign_up_owner: SignUp,
    migrated_engine: Engine,
    approved_invite: Callable[[TestClient, str], dict[str, Any]],
) -> None:
    john, maria = make_client(), make_client()
    mykonos = sign_up_owner(john, OWNER_EMAIL)["restaurant_id"]
    maria_id = sign_up_owner(maria, MARIA)["user_id"]
    invite = approved_invite(john, MARIA)
    # Maria became a member some other way after the invite was sent.
    with migrated_engine.begin() as connection:
        add_membership(connection, mykonos, maria_id, "kitchen_manager")

    response = join(maria, invite["token"])

    assert response.status_code == 409
    assert response.json() == {"detail": "You are already a member of this restaurant."}
    assert not is_accepted(migrated_engine, invite["invite_id"])


def test_joining_needs_a_session(
    make_client: ClientFactory,
    sign_up_owner: SignUp,
    approved_invite: Callable[[TestClient, str], dict[str, Any]],
) -> None:
    john = make_client()
    sign_up_owner(john, OWNER_EMAIL)
    invite = approved_invite(john, MARIA)

    assert join(make_client(), invite["token"]).status_code == 401
