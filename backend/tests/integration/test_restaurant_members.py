# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #205: owners manage the members of their current restaurant
through the real API. A restaurant always keeps at least one owner, and a changed or removed
membership applies to the member's next request, with the session they already have."""

import threading
import time
from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.core.auth import FORBIDDEN_ERROR, NO_RESTAURANT_ERROR
from tests.conftest import signup_payload

ClientFactory = Callable[[], TestClient]
SignUp = Callable[[TestClient, str], dict[str, Any]]

JOHN = "john@mykonos.example.com"
KIM = "kim@mykonos.example.com"
LAST_OWNER_ERROR = "A restaurant needs at least one owner. Make someone else an owner first."


def pick(client: TestClient, restaurant_id: str) -> Any:
    return client.put("/api/auth/current-restaurant", json={"restaurant_id": restaurant_id})


def add_kitchen_manager(
    owner: TestClient, make_client: ClientFactory, email: str, restaurant_id: str
) -> tuple[TestClient, str]:
    """Invites the email as kitchen manager; it signs up, joins and picks the restaurant.
    Returns its client and user id."""
    invite = owner.post("/api/invites", json={"email": email})
    assert invite.status_code == 201, invite.text
    manager = make_client()
    signed_up = manager.post("/api/auth/signup", json=signup_payload(email))
    assert signed_up.status_code == 201, signed_up.text
    joined = manager.post("/api/invites/join", json={"token": invite.json()["token"]})
    assert joined.status_code == 201, joined.text
    assert pick(manager, restaurant_id).status_code == 200
    user_id: str = signed_up.json()["user_id"]
    return manager, user_id


def set_role(client: TestClient, user_id: str, role: str) -> Any:
    return client.patch(f"/api/restaurant/members/{user_id}", json={"role": role})


def roles(client: TestClient) -> dict[str, str]:
    response = client.get("/api/restaurant/members")
    assert response.status_code == 200, response.text
    return {member["email"]: member["role"] for member in response.json()}


def test_an_owner_lists_the_members(make_client: ClientFactory, sign_up_owner: SignUp) -> None:
    owner = make_client()
    body = sign_up_owner(owner, JOHN)
    _, kim_id = add_kitchen_manager(owner, make_client, KIM, body["restaurant_id"])

    response = owner.get("/api/restaurant/members")

    assert response.json() == [
        {
            "user_id": body["user_id"],
            "email": JOHN,
            "first_name": "John",
            "last_name": "Doe",
            "role": "owner",
        },
        {
            "user_id": kim_id,
            "email": KIM,
            "first_name": "John",
            "last_name": "Doe",
            "role": "kitchen_manager",
        },
    ]
    assert "phone_number" not in response.text


def test_a_promoted_kitchen_manager_gets_owner_access_on_the_next_request(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    owner = make_client()
    restaurant_id = sign_up_owner(owner, JOHN)["restaurant_id"]
    kim, kim_id = add_kitchen_manager(owner, make_client, KIM, restaurant_id)
    assert kim.get("/api/restaurant/members").status_code == 403

    response = set_role(owner, kim_id, "owner")

    assert response.status_code == 200, response.text
    assert response.json()["role"] == "owner"
    # Same session as before the promotion.
    assert roles(kim) == {JOHN: "owner", KIM: "owner"}
    assert [r["id"] for r in kim.get("/api/restaurants").json()] == [restaurant_id]


def test_the_last_owner_cannot_be_demoted_or_removed(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    owner = make_client()
    body = sign_up_owner(owner, JOHN)
    add_kitchen_manager(owner, make_client, KIM, body["restaurant_id"])

    for response in (
        set_role(owner, body["user_id"], "kitchen_manager"),
        owner.delete(f"/api/restaurant/members/{body['user_id']}"),
    ):
        assert response.status_code == 409
        assert response.json() == {"detail": LAST_OWNER_ERROR}
    assert roles(owner) == {JOHN: "owner", KIM: "kitchen_manager"}


def test_an_owner_steps_down_once_there_is_another_owner(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    john = make_client()
    body = sign_up_owner(john, JOHN)
    kim, kim_id = add_kitchen_manager(john, make_client, KIM, body["restaurant_id"])
    assert set_role(john, kim_id, "owner").status_code == 200

    assert set_role(john, body["user_id"], "kitchen_manager").status_code == 200

    assert john.get("/api/restaurant/members").status_code == 403
    assert roles(kim) == {JOHN: "kitchen_manager", KIM: "owner"}
    # Kim is now the last owner.
    assert set_role(kim, kim_id, "kitchen_manager").status_code == 409


def test_a_removed_member_loses_access_on_the_next_request(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    owner = make_client()
    restaurant_id = sign_up_owner(owner, JOHN)["restaurant_id"]
    kim, kim_id = add_kitchen_manager(owner, make_client, KIM, restaurant_id)
    assert kim.get("/api/restaurant").status_code == 200

    response = owner.delete(f"/api/restaurant/members/{kim_id}")

    assert response.status_code == 200
    assert response.json() == {"message": "Member removed."}
    refused = kim.get("/api/restaurant")
    assert refused.status_code == 403
    assert refused.json() == {"detail": NO_RESTAURANT_ERROR}
    assert kim.get("/api/auth/me").json()["restaurants"] == []
    assert pick(kim, restaurant_id).status_code == 404
    assert roles(owner) == {JOHN: "owner"}
    with migrated_engine.connect() as connection:  # the account itself stays
        users = connection.execute(
            text("SELECT count(*) FROM users WHERE id = :id"), {"id": kim_id}
        ).scalar_one()
    assert users == 1


def test_kitchen_managers_cannot_manage_members(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    owner = make_client()
    body = sign_up_owner(owner, JOHN)
    kim, kim_id = add_kitchen_manager(owner, make_client, KIM, body["restaurant_id"])

    for response in (
        kim.get("/api/restaurant/members"),
        set_role(kim, kim_id, "owner"),
        set_role(kim, body["user_id"], "kitchen_manager"),
        kim.delete(f"/api/restaurant/members/{body['user_id']}"),
    ):
        assert response.status_code == 403
        assert response.json() == {"detail": FORBIDDEN_ERROR}
    assert roles(owner) == {JOHN: "owner", KIM: "kitchen_manager"}


def test_members_of_another_restaurant_are_out_of_reach(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    john, maria = make_client(), make_client()
    sign_up_owner(john, JOHN)
    marias = sign_up_owner(maria, "maria@athens.example.com")

    for response in (
        set_role(john, marias["user_id"], "kitchen_manager"),
        john.delete(f"/api/restaurant/members/{marias['user_id']}"),
    ):
        assert response.status_code == 404
        assert response.json() == {"detail": "Member not found."}
    assert roles(maria) == {"maria@athens.example.com": "owner"}
    assert "maria@athens.example.com" not in roles(john)


def test_two_owners_demoting_each_other_at_once_leave_one_owner(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    john = make_client()
    body = sign_up_owner(john, JOHN)
    restaurant_id, john_id = body["restaurant_id"], body["user_id"]
    kim, kim_id = add_kitchen_manager(john, make_client, KIM, restaurant_id)
    assert set_role(john, kim_id, "owner").status_code == 200
    results: list[int] = []

    # John's demotion of Kim is in progress: it holds the restaurant's lock and has not
    # committed yet. Kim, still an owner, tries to demote John at the same moment.
    with migrated_engine.connect() as johns_request:
        johns_request.execute(
            text("SELECT id FROM restaurants WHERE id = :id FOR UPDATE"), {"id": restaurant_id}
        )
        johns_request.execute(
            text(
                "UPDATE restaurant_memberships SET role = 'kitchen_manager' "
                "WHERE restaurant_id = :restaurant_id AND user_id = :user_id"
            ),
            {"restaurant_id": restaurant_id, "user_id": kim_id},
        )
        kims_request = threading.Thread(
            target=lambda: results.append(set_role(kim, john_id, "kitchen_manager").status_code)
        )
        kims_request.start()
        time.sleep(0.5)  # let Kim's request reach the lock
        johns_request.commit()
        kims_request.join(timeout=10)

    assert results == [409]
    assert roles(john) == {JOHN: "owner", KIM: "kitchen_manager"}
