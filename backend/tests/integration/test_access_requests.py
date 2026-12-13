# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #220: the powr team invites owners and approves, declines or
resends access requests, through the real API and a real database."""

from collections.abc import Callable
from typing import Any
from urllib.parse import unquote
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.integrations.email.fake import FakeEmailSender
from tests.conftest import TEST_PASSWORD, signup_payload

ClientFactory = Callable[[], TestClient]
SignUp = Callable[[TestClient, str], dict[str, Any]]

ADMIN = "team@powr.example.com"
NEW_OWNER = "elena@athens.example.com"
OWNER = "john@mykonos.example.com"
MANAGER = "marco@mykonos.example.com"
BASE = "/api/admin/access-requests"
NEW_PASSWORD = "Own3r!Password"


@pytest.fixture
def admin(make_client: ClientFactory, migrated_engine: Engine) -> TestClient:
    """A signed-in powr team member (no restaurant of their own)."""
    client = make_client()
    assert client.post("/api/auth/signup", json=signup_payload(ADMIN)).status_code == 201
    with migrated_engine.begin() as connection:
        connection.execute(
            text("UPDATE users SET is_platform_admin = TRUE WHERE email = :email"),
            {"email": ADMIN},
        )
    return client


def add_request(
    engine: Engine,
    email: str,
    *,
    restaurant_id: str | None = None,
    requested_by_email: str | None = None,
) -> str:
    """A waiting request: an owner's when there is no restaurant, else a kitchen manager's."""
    with engine.begin() as connection:
        request_id: UUID = connection.execute(
            text(
                "INSERT INTO access_requests (role, email, restaurant_id, requested_by) "
                "VALUES (:role, :email, :restaurant_id, "
                "(SELECT id FROM users WHERE email = :requested_by)) RETURNING id"
            ),
            {
                "role": "owner" if restaurant_id is None else "kitchen_manager",
                "email": email,
                "restaurant_id": restaurant_id,
                "requested_by": requested_by_email,
            },
        ).scalar_one()
    return str(request_id)


def token_in(outbox: FakeEmailSender, to: str) -> str:
    """The invite token in the newest email to this address."""
    message = [m for m in outbox.sent if m.to == to][-1]
    return unquote(message.text.split("token=", 1)[1].split()[0])


def accept(client: TestClient, token: str) -> Any:
    payload = {"token": token, "password": NEW_PASSWORD, "eula_accepted": True}
    return client.post("/api/invites/accept", json=payload)


def invite_owner(admin: TestClient, email: str = NEW_OWNER) -> dict[str, Any]:
    response = admin.post(f"{BASE}/owner-invites", json={"email": email})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def test_only_platform_admins_reach_the_endpoints(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    owner = make_client()
    sign_up_owner(owner, OWNER)
    request_id = add_request(migrated_engine, NEW_OWNER)

    # Signed in but not on the powr team: the pages look like they do not exist.
    assert owner.get(BASE).status_code == 404
    assert owner.get("/api/admin/onboarding-progress").status_code == 404
    assert owner.post(f"{BASE}/owner-invites", json={"email": NEW_OWNER}).status_code == 404
    for action in ("approve", "decline", "resend"):
        assert owner.post(f"{BASE}/{request_id}/{action}").status_code == 404
    assert make_client().get(BASE).status_code == 401


def test_admin_onboarding_progress_tracks_step_transitions(
    admin: TestClient,
    make_client: ClientFactory,
    sign_up_owner: SignUp,
    migrated_engine: Engine,
) -> None:
    owner = make_client()
    restaurant_id = sign_up_owner(owner, OWNER)["restaurant_id"]

    initial = admin.get("/api/admin/onboarding-progress")
    assert initial.status_code == 200, initial.text
    row = next(item for item in initial.json() if item["restaurant_id"] == restaurant_id)
    assert row["current_step"] == "toast"
    assert row["duration_is_estimated"] is False

    with migrated_engine.begin() as connection:
        connection.execute(
            text("""
                INSERT INTO pos_connections (
                    restaurant_id, provider, location_id, client_id, client_secret
                )
                VALUES (:restaurant_id, 'TOAST', 'location-1', 'client-id', 'encrypted-secret')
            """),
            {"restaurant_id": restaurant_id},
        )

    progressed = admin.get("/api/admin/onboarding-progress")
    assert progressed.status_code == 200, progressed.text
    updated = next(item for item in progressed.json() if item["restaurant_id"] == restaurant_id)
    assert updated["current_step"] == "address"
    assert updated["duration_is_estimated"] is False
    assert updated["step_started_at"] > row["step_started_at"]


def test_owner_kitchen_manager_invite_waits_for_admin_approval(
    make_client: ClientFactory,
    sign_up_owner: SignUp,
    admin: TestClient,
    migrated_engine: Engine,
    email_outbox: FakeEmailSender,
) -> None:
    owner = make_client()
    restaurant = sign_up_owner(owner, OWNER)
    response = owner.post("/api/invites", json={"email": MANAGER})

    assert response.status_code == 201, response.text
    request = response.json()
    assert request["status"] == "pending"
    assert request["requested_by_email"] == OWNER
    assert "token" not in request
    assert email_outbox.sent == []
    with migrated_engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM invites WHERE email = :email"), {"email": MANAGER}
            ).scalar_one()
            == 0
        )

    listed = owner.get("/api/invites/requests")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [request["id"]]
    assert listed.json()[0]["restaurant_id"] == restaurant["restaurant_id"]

    duplicate = owner.post("/api/invites", json={"email": MANAGER})
    assert duplicate.status_code == 201
    assert duplicate.json()["id"] == request["id"]

    approved = admin.post(f"{BASE}/{request['id']}/approve")
    assert approved.status_code == 200, approved.text
    assert approved.json()["email_sent"] is True
    assert email_outbox.sent[-1].to == MANAGER

    refreshed = owner.get("/api/invites/requests")
    assert refreshed.status_code == 200
    assert refreshed.json()[0]["status"] == "approved"


def test_admin_invites_an_owner_with_a_link_valid_for_7_days(
    admin: TestClient, migrated_engine: Engine, email_outbox: FakeEmailSender
) -> None:
    body = invite_owner(admin, "Elena@Athens.example.com")

    assert body["email_sent"] is True
    request = body["request"]
    assert request["email"] == NEW_OWNER
    assert request["role"] == "owner"
    assert request["status"] == "approved"
    assert request["restaurant_id"] is None
    assert request["requested_by_email"] == ADMIN
    assert request["decided_by_email"] == ADMIN
    assert request["invite_accepted_at"] is None
    [message] = email_outbox.sent
    assert message.to == NEW_OWNER
    assert "7 days" in message.text
    with migrated_engine.connect() as connection:
        invite = connection.execute(
            text(
                "SELECT role, restaurant_id, expires_at - created_at AS valid_for FROM invites "
                "WHERE email = :email"
            ),
            {"email": NEW_OWNER},
        ).one()
    assert invite.role == "owner"
    assert invite.restaurant_id is None
    assert abs(invite.valid_for.total_seconds() - 7 * 24 * 3600) < 60


def test_an_invited_owner_creates_an_account_with_no_restaurant_yet(
    admin: TestClient, make_client: ClientFactory, email_outbox: FakeEmailSender
) -> None:
    invite_owner(admin)

    response = accept(make_client(), token_in(email_outbox, NEW_OWNER))

    assert response.status_code == 201, response.text
    assert response.json()["role"] == "owner"
    assert response.json()["restaurant_id"] is None
    owner = make_client()
    login = owner.post("/api/auth/login", json={"email": NEW_OWNER, "password": NEW_PASSWORD})
    assert login.status_code == 200, login.text
    assert login.json()["restaurant_id"] is None
    assert login.json()["is_platform_admin"] is False
    # The admin page shows the link was used.
    [listed] = admin.get(BASE).json()
    assert listed["invite_accepted_at"] is not None


def test_inviting_again_sends_a_new_link_and_the_old_one_stops_working(
    admin: TestClient, make_client: ClientFactory, email_outbox: FakeEmailSender
) -> None:
    first = invite_owner(admin)
    old_token = token_in(email_outbox, NEW_OWNER)

    second = invite_owner(admin)

    assert second["request"]["id"] == first["request"]["id"]
    assert accept(make_client(), old_token).status_code == 400
    assert accept(make_client(), token_in(email_outbox, NEW_OWNER)).status_code == 201


def test_an_email_that_already_has_an_account_is_not_invited(
    admin: TestClient, make_client: ClientFactory, email_outbox: FakeEmailSender
) -> None:
    assert make_client().post("/api/auth/signup", json=signup_payload(NEW_OWNER)).status_code == 201

    response = admin.post(f"{BASE}/owner-invites", json={"email": NEW_OWNER})

    assert response.status_code == 409
    assert email_outbox.sent == []


def test_approving_an_owner_request_sends_the_invite(
    admin: TestClient, migrated_engine: Engine, email_outbox: FakeEmailSender
) -> None:
    request_id = add_request(migrated_engine, NEW_OWNER)

    response = admin.post(f"{BASE}/{request_id}/approve")

    assert response.status_code == 200, response.text
    assert response.json()["request"]["status"] == "approved"
    assert response.json()["request"]["decided_at"] is not None
    assert response.json()["request"]["invite_expires_at"] is not None
    assert [m.to for m in email_outbox.sent] == [NEW_OWNER]
    # A decided request cannot be decided again.
    assert admin.post(f"{BASE}/{request_id}/approve").status_code == 409
    assert admin.post(f"{BASE}/{request_id}/decline").status_code == 409


def test_approving_a_kitchen_manager_sends_the_restaurants_72_hour_invite(
    admin: TestClient,
    make_client: ClientFactory,
    sign_up_owner: SignUp,
    migrated_engine: Engine,
    email_outbox: FakeEmailSender,
) -> None:
    owner = make_client()
    restaurant_id = sign_up_owner(owner, OWNER)["restaurant_id"]
    request_id = add_request(
        migrated_engine, MANAGER, restaurant_id=restaurant_id, requested_by_email=OWNER
    )

    response = admin.post(f"{BASE}/{request_id}/approve")

    assert response.status_code == 200, response.text
    assert response.json()["request"]["restaurant_name"] == f"Restaurant of {OWNER}"
    assert response.json()["request"]["requested_by_email"] == OWNER
    [message] = email_outbox.sent
    assert message.to == MANAGER
    assert "72 hours" in message.text
    accepted = accept(make_client(), token_in(email_outbox, MANAGER))
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()["restaurant_id"] == restaurant_id
    assert accepted.json()["role"] == "kitchen_manager"


def test_declining_an_owner_request_tells_the_person(
    admin: TestClient, migrated_engine: Engine, email_outbox: FakeEmailSender
) -> None:
    request_id = add_request(migrated_engine, NEW_OWNER)

    response = admin.post(f"{BASE}/{request_id}/decline")

    assert response.status_code == 200, response.text
    assert response.json()["request"]["status"] == "declined"
    assert response.json()["email_sent"] is True
    [message] = email_outbox.sent
    assert message.to == NEW_OWNER
    assert "token=" not in message.text
    with migrated_engine.connect() as connection:
        invites = connection.execute(text("SELECT COUNT(*) FROM invites")).scalar_one()
    assert invites == 0


def test_declining_a_kitchen_manager_tells_the_owner_who_asked(
    admin: TestClient,
    make_client: ClientFactory,
    sign_up_owner: SignUp,
    migrated_engine: Engine,
    email_outbox: FakeEmailSender,
) -> None:
    restaurant_id = sign_up_owner(make_client(), OWNER)["restaurant_id"]
    request_id = add_request(
        migrated_engine, MANAGER, restaurant_id=restaurant_id, requested_by_email=OWNER
    )

    response = admin.post(f"{BASE}/{request_id}/decline")

    assert response.status_code == 200, response.text
    [message] = email_outbox.sent
    assert message.to == OWNER
    assert MANAGER in message.text


def test_resend_replaces_the_link_until_it_is_used(
    admin: TestClient,
    make_client: ClientFactory,
    migrated_engine: Engine,
    email_outbox: FakeEmailSender,
) -> None:
    request_id = invite_owner(admin)["request"]["id"]
    old_token = token_in(email_outbox, NEW_OWNER)

    response = admin.post(f"{BASE}/{request_id}/resend")

    assert response.status_code == 200, response.text
    assert len(email_outbox.sent) == 2
    assert accept(make_client(), old_token).status_code == 400
    assert accept(make_client(), token_in(email_outbox, NEW_OWNER)).status_code == 201
    # Used: nothing to resend.
    assert admin.post(f"{BASE}/{request_id}/resend").status_code == 409
    # A waiting request has no link yet.
    waiting = add_request(migrated_engine, "nikos@example.com")
    assert admin.post(f"{BASE}/{waiting}/resend").status_code == 409


def test_an_owner_invite_cannot_be_used_to_join_a_restaurant(
    admin: TestClient, make_client: ClientFactory, email_outbox: FakeEmailSender
) -> None:
    invite_owner(admin)
    elena = make_client()
    assert elena.post("/api/auth/signup", json=signup_payload(NEW_OWNER)).status_code == 201

    response = elena.post("/api/invites/join", json={"token": token_in(email_outbox, NEW_OWNER)})

    assert response.status_code == 400


def test_the_list_shows_waiting_requests_first_and_filters_by_status(
    admin: TestClient, migrated_engine: Engine
) -> None:
    first = add_request(migrated_engine, "first@example.com")
    second = add_request(migrated_engine, "second@example.com")
    approved = invite_owner(admin)["request"]["id"]

    everything = [r["id"] for r in admin.get(BASE).json()]
    pending = [r["id"] for r in admin.get(BASE, params={"status": "pending"}).json()]

    assert everything == [first, second, approved]
    assert pending == [first, second]
    assert admin.get(BASE, params={"status": "unknown"}).status_code == 422


def test_an_unknown_request_is_not_found(admin: TestClient) -> None:
    missing = "00000000-0000-0000-0000-000000000001"
    for action in ("approve", "decline", "resend"):
        assert admin.post(f"{BASE}/{missing}/{action}").status_code == 404


def test_the_login_says_who_is_a_platform_admin(make_client: ClientFactory, admin: Any) -> None:
    client = make_client()
    login = client.post("/api/auth/login", json={"email": ADMIN, "password": TEST_PASSWORD})

    assert login.status_code == 200, login.text
    assert login.json()["is_platform_admin"] is True
    assert client.get("/api/auth/me").json()["is_platform_admin"] is True


def test_an_owner_request_is_not_approved_once_the_email_has_an_account(
    admin: TestClient,
    make_client: ClientFactory,
    migrated_engine: Engine,
    email_outbox: FakeEmailSender,
) -> None:
    request_id = add_request(migrated_engine, NEW_OWNER)
    assert make_client().post("/api/auth/signup", json=signup_payload(NEW_OWNER)).status_code == 201

    assert admin.post(f"{BASE}/{request_id}/approve").status_code == 409
    assert admin.get(BASE, params={"status": "pending"}).json()[0]["id"] == request_id
    assert email_outbox.sent == []
