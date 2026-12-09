# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Authentication endpoints reject requests when security state cannot be persisted."""

from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.auth import router
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import create_session_token
from app.modules.auth import service


@pytest.fixture
def auth_client(settings: Settings) -> Iterator[TestClient]:
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: None
    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as client:
        yield client


def fail_storage(*_args: object, **_kwargs: object) -> None:
    raise service.AuthStorageError


@pytest.mark.parametrize(
    "failing_operation",
    ["login_is_rate_limited", "record_failed_login", "clear_failed_logins"],
)
def test_login_fails_closed_on_storage_error(
    auth_client: TestClient, monkeypatch: pytest.MonkeyPatch, failing_operation: str
) -> None:
    account = service.Account(
        user_id=uuid4(), email="john@example.com", restaurant_id=uuid4(), role="owner"
    )
    monkeypatch.setattr(service, "login_is_rate_limited", lambda *_a, **_kw: False)
    if failing_operation == "record_failed_login":

        def invalid_credentials(*_args: object, **_kwargs: object) -> None:
            raise service.InvalidCredentialsError

        monkeypatch.setattr(service, "authenticate", invalid_credentials)
    else:
        monkeypatch.setattr(service, "authenticate", lambda *_a, **_kw: account)
    monkeypatch.setattr(service, failing_operation, fail_storage)

    response = auth_client.post(
        "/api/auth/login", json={"email": "john@example.com", "password": "password"}
    )

    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected error occurred during login."}
    assert "set-cookie" not in response.headers


def test_logout_fails_when_session_revocation_fails(
    auth_client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    token = create_session_token(str(uuid4()), str(uuid4()), secret_key=settings.session_secret_key)
    auth_client.cookies.set(settings.session_cookie_name, token)
    monkeypatch.setattr(service, "revoke_session", fail_storage)

    response = auth_client.post("/api/auth/logout")

    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected error occurred during logout."}
    assert "set-cookie" not in response.headers
