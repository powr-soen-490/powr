# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""POS credentials HTTP contracts with real session authentication and a stubbed database."""

import base64
import logging
from typing import Any
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx2 import Response
from itsdangerous import TimestampSigner
from pydantic import PostgresDsn, SecretStr
from pydantic_settings import SettingsConfigDict
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core import encryption
from app.core.auth import CurrentUser
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import create_session_token, revoke_session_token

ENDPOINT = "/api/pos/credentials"
ENDPOINTS = [
    ("GET", f"{ENDPOINT}?pos_name=TOAST"),
    ("GET", f"{ENDPOINT}/all"),
]
PAYLOAD = {"pos_name": "TOAST", "client_id": "test-client", "client_secret": "test-secret"}


class PosRequestTestSettings(Settings):
    """Prevent request tests from depending on local credentials or encryption keys."""

    model_config = SettingsConfigDict(env_file=None)


@pytest.fixture
def settings() -> Settings:
    return PosRequestTestSettings(
        database_url=PostgresDsn("postgresql://powr:powr@localhost/powr_test"),
        pos_credentials_encryption_key=SecretStr(
            base64.urlsafe_b64encode(bytes(range(32))).decode()
        ),
    )


@pytest.fixture
def db(app: FastAPI, settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Mock:
    session = Mock(spec=Session)
    session.execute.return_value.first.return_value = None
    session.execute.return_value.mappings.return_value.first.return_value = None
    session.execute.return_value.mappings.return_value.all.return_value = []
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_settings] = lambda: settings
    monkeypatch.setattr(encryption, "get_settings", lambda: settings)
    return session


def session_token(settings: Settings, user: CurrentUser | None = None) -> str:
    # Claiming owner in a signed token must never override a current database role.
    return create_session_token(
        str(user.user_id if user else uuid4()),
        str(user.restaurant_id if user else uuid4()),
        role="owner",
        secret_key=settings.session_secret_key,
    )


def authenticate(
    client: TestClient, settings: Settings, db: Mock, role: str = "owner"
) -> CurrentUser:
    user = CurrentUser(uuid4(), "member@example.com", uuid4(), "Test restaurant", role)
    db.execute.return_value.first.return_value = user
    client.cookies.set(settings.session_cookie_name, session_token(settings, user))
    return user


@pytest.fixture
def owner(client: TestClient, settings: Settings, db: Mock) -> CurrentUser:
    return authenticate(client, settings, db)


def request(client: TestClient, method: str, path: str) -> Response:
    return client.request(method, path)


def login_summary() -> dict[str, Any]:
    """A row of the login summary query: what the browser may see of a saved login."""
    return {
        "id": uuid4(),
        "pos_name": "TOAST",
        "client_id": "test-client",
        "needs_reconnect": False,
    }


def pos_queries(db: Mock) -> list[tuple[str, dict[str, Any]]]:
    """Every query after the session lookup, with its parameters."""
    return [
        (" ".join(str(call.args[0]).split()), call.args[1])
        for call in db.execute.call_args_list[1:]
    ]


@pytest.mark.parametrize("method, path", ENDPOINTS)
@pytest.mark.parametrize("cookie_state", ["missing", "tampered", "expired", "revoked"])
def test_invalid_sessions_cannot_access_credentials(
    client: TestClient,
    settings: Settings,
    db: Mock,
    monkeypatch: pytest.MonkeyPatch,
    method: str,
    path: str,
    cookie_state: str,
) -> None:
    if cookie_state == "tampered":
        client.cookies.set(settings.session_cookie_name, "not-a-valid-token")
    elif cookie_state == "expired":
        with monkeypatch.context() as patch:
            patch.setattr(TimestampSigner, "get_timestamp", lambda self: 0)
            token = session_token(settings)
        client.cookies.set(settings.session_cookie_name, token)
    elif cookie_state == "revoked":
        token = session_token(settings)
        revoke_session_token(token)
        client.cookies.set(settings.session_cookie_name, token)

    response = request(client, method, path)

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated."}
    db.execute.assert_not_called()
    db.commit.assert_not_called()


@pytest.mark.parametrize("method, path", ENDPOINTS)
def test_removed_membership_cannot_access_credentials(
    client: TestClient, settings: Settings, db: Mock, method: str, path: str
) -> None:
    client.cookies.set(settings.session_cookie_name, session_token(settings))

    response = request(client, method, path)

    assert response.status_code == 401
    assert db.execute.call_count == 1
    db.commit.assert_not_called()


@pytest.mark.parametrize("method, path", ENDPOINTS)
def test_database_role_overrides_owner_claim_in_cookie(
    client: TestClient, settings: Settings, db: Mock, method: str, path: str
) -> None:
    user = authenticate(client, settings, db, role="kitchen_manager")

    response = request(client, method, path)

    assert response.status_code == 403
    assert response.json() == {"detail": "You do not have permission to do this."}
    assert db.execute.call_args.args[1] == {
        "user_id": user.user_id,
        "restaurant_id": user.restaurant_id,
    }
    assert db.execute.call_count == 1
    db.commit.assert_not_called()


@pytest.mark.parametrize("method, path", ENDPOINTS)
def test_logged_out_cookie_cannot_be_replayed(
    client: TestClient, settings: Settings, db: Mock, method: str, path: str
) -> None:
    token = session_token(settings)
    client.cookies.set(settings.session_cookie_name, token)
    assert client.post("/api/auth/logout").status_code == 200
    client.cookies.set(settings.session_cookie_name, token)

    assert request(client, method, path).status_code == 401
    db.execute.assert_not_called()
    db.commit.assert_not_called()


def test_owner_gets_their_restaurants_login_without_secrets(
    client: TestClient, owner: CurrentUser, db: Mock
) -> None:
    row = login_summary()
    db.execute.return_value.mappings.return_value.first.return_value = row

    response = client.get(ENDPOINT, params={"pos_name": "TOAST"})

    assert response.status_code == 200
    assert response.json() == {
        "id": str(row["id"]),
        "pos_name": "TOAST",
        "client_id": "test-client",
        "needs_reconnect": False,
    }
    [(sql, params)] = pos_queries(db)
    assert params == {"restaurant_id": owner.restaurant_id, "provider": "TOAST"}
    assert "client_secret" not in sql and "access_token" not in sql
    db.commit.assert_not_called()


@pytest.mark.parametrize("empty", [False, True])
def test_owner_lists_their_restaurants_logins_or_an_empty_list(
    client: TestClient, owner: CurrentUser, db: Mock, empty: bool
) -> None:
    row = login_summary()
    db.execute.return_value.mappings.return_value.all.return_value = [] if empty else [row]

    response = client.get(f"{ENDPOINT}/all")

    assert response.status_code == 200
    assert response.json() == (
        []
        if empty
        else [
            {
                "id": str(row["id"]),
                "pos_name": "TOAST",
                "client_id": "test-client",
                "needs_reconnect": False,
            }
        ]
    )
    [(sql, params)] = pos_queries(db)
    assert params == {"restaurant_id": owner.restaurant_id}
    assert "client_secret" not in sql and "access_token" not in sql
    db.commit.assert_not_called()


def test_a_restaurant_without_a_connection_gets_404(
    client: TestClient, owner: CurrentUser, db: Mock
) -> None:
    response = client.get(ENDPOINT, params={"pos_name": "TOAST"})

    assert response.status_code == 404
    assert response.json() == {"detail": "POS credentials not found for this provider."}
    assert db.execute.call_count == 2
    db.commit.assert_not_called()


@pytest.mark.parametrize("method", ["POST", "PATCH", "DELETE"])
def test_credentials_are_only_saved_by_connecting(
    client: TestClient, owner: CurrentUser, db: Mock, method: str
) -> None:
    response = client.request(method, ENDPOINT, params={"pos_name": "TOAST"}, json=PAYLOAD)

    assert response.status_code == 405
    db.commit.assert_not_called()


@pytest.mark.parametrize("params", [{}, {"pos_name": "UNKNOWN"}, {"pos_name": "toast"}])
def test_single_provider_query_is_validated(
    client: TestClient, owner: CurrentUser, db: Mock, params: dict[str, str]
) -> None:
    assert client.get(ENDPOINT, params=params).status_code == 422
    db.commit.assert_not_called()
    assert db.execute.call_count == 1


@pytest.mark.parametrize("method, path", ENDPOINTS)
def test_database_errors_return_safe_500_and_rollback(
    client: TestClient,
    owner: CurrentUser,
    db: Mock,
    method: str,
    path: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    db.execute.side_effect = [
        db.execute.return_value,
        SQLAlchemyError("private database details"),
    ]

    response = request(client, method, path)

    assert response.status_code == 500
    assert "private" not in response.text
    db.rollback.assert_called_once_with()
    db.commit.assert_not_called()
    # The router names the restaurant; the error itself can quote saved secrets.
    [warning] = [r for r in caplog.records if r.name == "app.api.pos.credentials"]
    assert warning.levelno == logging.WARNING
    assert str(owner.restaurant_id) in warning.getMessage()
    assert "private" not in caplog.text


def test_openapi_has_dedicated_read_models_and_no_list_request_body(app: FastAPI) -> None:
    schema = app.openapi()
    assert set(schema["paths"][ENDPOINT]) == {"get"}
    listing = schema["paths"][f"{ENDPOINT}/all"]["get"]
    assert "requestBody" not in listing and not listing.get("parameters")
    response = listing["responses"]["200"]["content"]["application/json"]["schema"]
    assert response["type"] == "array"
    assert response["items"]["$ref"].endswith("/PosCredentialsResponse")
    fields = schema["components"]["schemas"]["PosCredentialsResponse"]["properties"]
    assert set(fields) == {"id", "pos_name", "client_id", "needs_reconnect"}
