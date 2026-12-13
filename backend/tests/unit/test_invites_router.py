# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Unit tests for the invite endpoints (issue #42), with the database and service stubbed."""

from collections.abc import Iterator
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import CurrentUser, SignedInUser, get_signed_in_user, require_owner
from app.core.database import get_db
from app.modules.access_requests import service as access_request_service
from app.modules.invites import service

OWNER = CurrentUser(uuid4(), "john@example.com", uuid4(), "Mykonos Grill", "owner")
MARIA = SignedInUser(uuid4(), "maria@example.com", None, None, None)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: None
    app.dependency_overrides[require_owner] = lambda: OWNER
    app.dependency_overrides[get_signed_in_user] = lambda: MARIA
    with TestClient(app) as test_client:
        yield test_client


def fail_with(error: Exception) -> object:
    def stub(*_args: object, **_kwargs: object) -> None:
        raise error

    return stub


def test_create_returns_a_pending_request(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    request = access_request_service.AccessRequest(
        uuid4(),
        "kitchen_manager",
        "marco@example.com",
        "pending",
        OWNER.restaurant_id,
        "Mykonos Grill",
        OWNER.email,
        None,
        None,
        datetime.now(UTC),
        None,
        None,
    )
    monkeypatch.setattr(
        access_request_service, "request_kitchen_manager", lambda *_a, **_k: request
    )
    response = client.post("/api/invites", json={"email": "marco@example.com"})
    assert response.status_code == 201
    assert response.json()["status"] == "pending"
    assert response.json()["email"] == "marco@example.com"
    assert "token" not in response.json()


def test_team_request_list_is_restaurant_scoped(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    request = access_request_service.AccessRequest(
        uuid4(),
        "kitchen_manager",
        "marco@example.com",
        "pending",
        OWNER.restaurant_id,
        "Mykonos Grill",
        OWNER.email,
        None,
        None,
        datetime.now(UTC),
        None,
        None,
    )
    calls: list[tuple[object, ...]] = []

    def list_requests(
        *_args: object, **kwargs: object
    ) -> list[access_request_service.AccessRequest]:
        calls.append(_args)
        return [request]

    monkeypatch.setattr(access_request_service, "list_restaurant_requests", list_requests)
    response = client.get("/api/invites/requests")

    assert response.status_code == 200
    assert response.json()[0]["status"] == "pending"
    assert calls == [(None, OWNER.restaurant_id)]


def test_create_for_an_existing_member_is_409(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        access_request_service,
        "request_kitchen_manager",
        fail_with(access_request_service.AlreadyMemberError()),
    )
    assert client.post("/api/invites", json={"email": "marco@example.com"}).status_code == 409


def test_revoke(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "revoke_invite", lambda *_a, **_k: None)
    assert client.delete(f"/api/invites/{uuid4()}").status_code == 200
    monkeypatch.setattr(service, "revoke_invite", fail_with(service.InviteNotFoundError()))
    assert client.delete(f"/api/invites/{uuid4()}").status_code == 404


def test_accept_creates_the_account(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    accepted = service.AcceptedInvite(uuid4(), uuid4(), "marco@example.com", "kitchen_manager")
    monkeypatch.setattr(service, "accept_invite", lambda *_a, **_k: accepted)
    response = client.post(
        "/api/invites/accept",
        json={"token": "abc", "password": "Str0ng!Password", "eula_accepted": True},
    )
    assert response.status_code == 201
    assert response.json()["role"] == "kitchen_manager"


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (service.InvitePolicyError("EULA acceptance is required."), 400),
        (service.InvalidInviteError(), 400),
        (service.AccountAlreadyExistsError(), 409),
    ],
)
def test_accept_errors(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, error: Exception, status_code: int
) -> None:
    monkeypatch.setattr(service, "accept_invite", fail_with(error))
    response = client.post(
        "/api/invites/accept",
        json={"token": "abc", "password": "Str0ng!Password", "eula_accepted": True},
    )
    assert response.status_code == status_code


def post_accept(client: TestClient) -> int:
    response = client.post(
        "/api/invites/accept",
        json={"token": "abc", "password": "Str0ng!Password", "eula_accepted": True},
    )
    return response.status_code


def test_accept_is_refused_after_too_many_invalid_links(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(service, "accept_invite", fail_with(service.InvalidInviteError()))
    for _ in range(10):
        assert post_accept(client) == 400
    assert post_accept(client) == 429

    # Even a valid link is refused from this client until the window ends.
    accepted = service.AcceptedInvite(uuid4(), uuid4(), "marco@example.com", "kitchen_manager")
    monkeypatch.setattr(service, "accept_invite", lambda *_a, **_k: accepted)
    assert post_accept(client) == 429


def test_policy_errors_do_not_count_towards_the_limit(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    error = service.InvitePolicyError("EULA acceptance is required.")
    monkeypatch.setattr(service, "accept_invite", fail_with(error))
    for _ in range(15):
        assert post_accept(client) == 400


def post_join(client: TestClient) -> int:
    return client.post("/api/invites/join", json={"token": "abc"}).status_code


def test_join_adds_the_signed_in_user(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    restaurant_id = uuid4()
    calls: list[dict[str, object]] = []

    def joined(*_args: object, **kwargs: object) -> service.AcceptedInvite:
        calls.append(kwargs)
        return service.AcceptedInvite(MARIA.user_id, restaurant_id, MARIA.email, "kitchen_manager")

    monkeypatch.setattr(service, "join_invite", joined)
    response = client.post("/api/invites/join", json={"token": "abc"})

    assert response.status_code == 201
    assert response.json()["restaurant_id"] == str(restaurant_id)
    # The account comes from the session, never from the request.
    assert calls == [{"token": "abc", "user_id": MARIA.user_id, "email": MARIA.email}]


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (service.InvalidInviteError(), 400),
        (service.AlreadyMemberError(), 409),
        (service.InviteStorageError(), 500),
    ],
)
def test_join_errors(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, error: Exception, status_code: int
) -> None:
    monkeypatch.setattr(service, "join_invite", fail_with(error))
    assert post_join(client) == status_code


def test_invalid_join_links_count_towards_the_same_limit_as_accept(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(service, "join_invite", fail_with(service.InvalidInviteError()))
    monkeypatch.setattr(service, "accept_invite", fail_with(service.InvalidInviteError()))
    for _ in range(5):
        assert post_join(client) == 400
        assert post_accept(client) == 400
    assert post_join(client) == 429
    assert post_accept(client) == 429
