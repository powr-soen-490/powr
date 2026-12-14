# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Issue #205: an owner with two restaurants, each with its own Toast connection, switching
between them with PUT /api/auth/current-restaurant. Each restaurant only sees and uses its own
connection and token, and an archived restaurant's imports are refused.

Real endpoints, sessions, token store and database; Toast is the recorded week behind a
transport that hands out one token per login, named after the client ID that asked for it.
TestClient runs each import's background task before it returns the response.
"""

import base64
import json
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.core import encryption
from app.core.config import Settings
from app.integrations.pos.toast.client import LOGIN_PATH
from app.integrations.pos.toast.recorded import recorded_toast_transport
from app.modules.pos import import_service, toast_tokens, transport
from app.modules.pos import sync_job_repository as jobs
from tests.conftest import restaurant_payload

CONNECTION = "/api/pos/toast/connection"
CREDENTIALS = "/api/pos/credentials"
IMPORTS = "/api/pos/toast/imports"
A_DAY = {"start_date": "2026-11-09", "end_date": "2026-11-09"}
FIRST = {"client_id": "first-client", "client_secret": "first-secret"}
SECOND = {"client_id": "second-client", "client_secret": "second-secret"}


class TokenPerLoginToast:
    """The recorded Toast week. Each login returns a new token named after its client ID, and
    every other request is recorded with the token it was sent with."""

    def __init__(self) -> None:
        self.logins: list[str] = []
        self.rejected_clients: set[str] = set()
        self.tokens_used: list[str] = []
        self._recorded = recorded_toast_transport()

    def transport(self) -> httpx2.MockTransport:
        return httpx2.MockTransport(self._handle)

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        if request.url.path == LOGIN_PATH:
            client_id = json.loads(request.content)["clientId"]
            self.logins.append(client_id)
            if client_id in self.rejected_clients:
                return httpx2.Response(401)
            token = {"accessToken": f"{client_id}-token-{len(self.logins)}", "expiresIn": 86400}
            return httpx2.Response(200, json={"token": token})
        self.tokens_used.append(request.headers["Authorization"].removeprefix("Bearer "))
        return self._recorded.handle_request(request)


@pytest.fixture
def toast(monkeypatch: pytest.MonkeyPatch) -> TokenPerLoginToast:
    key = SecretStr(base64.urlsafe_b64encode(bytes(range(32))).decode())
    settings = Settings(_env_file=None, pos_credentials_encryption_key=key)
    monkeypatch.setattr(encryption, "get_settings", lambda: settings)
    fake = TokenPerLoginToast()
    monkeypatch.setattr(transport, "toast_transport", fake.transport)
    return fake


class Owner:
    """One browser session of an owner with two restaurants, each connected to Toast."""

    def __init__(
        self, client: TestClient, sign_up: Callable[[TestClient, str], dict[str, Any]]
    ) -> None:
        self.client = client
        self.first = sign_up(client, "owner@example.com")["restaurant_id"]
        created = client.post("/api/restaurants", json=restaurant_payload("Second Grill"))
        assert created.status_code == 201, created.text
        self.second: str = created.json()["id"]

    def pick(self, restaurant_id: str) -> None:
        response = self.client.put(
            "/api/auth/current-restaurant", json={"restaurant_id": restaurant_id}
        )
        assert response.status_code == 200, response.text

    def connect(self, login: dict[str, str]) -> None:
        response = self.client.put(CONNECTION, json=login)
        assert response.status_code == 200, response.text

    def login_shown(self) -> Any:
        response = self.client.get(CREDENTIALS, params={"pos_name": "TOAST"})
        return response.json() if response.status_code == 200 else response.status_code

    def import_a_day(self) -> dict[str, Any]:
        assert self.client.post(IMPORTS, json=A_DAY).status_code == 202
        latest: dict[str, Any] = self.client.get(f"{IMPORTS}/latest").json()
        return latest


@pytest.fixture
def owner(
    make_client: Callable[[], TestClient],
    sign_up_owner: Callable[[TestClient, str], dict[str, Any]],
    toast: TokenPerLoginToast,
) -> Owner:
    """Both restaurants connected: the first with FIRST, the second with SECOND."""
    owner = Owner(make_client(), sign_up_owner)
    owner.connect(FIRST)
    owner.pick(owner.second)
    owner.connect(SECOND)
    owner.pick(owner.first)
    toast.tokens_used.clear()  # the connects' own requests
    return owner


def saved_logins(engine: Engine) -> dict[str, dict[str, Any]]:
    """Each restaurant's saved Toast login, its token decrypted, by restaurant id."""
    with engine.connect() as db:
        rows = db.execute(
            text(
                "SELECT restaurant_id, client_id, client_secret, access_token, needs_reconnect"
                " FROM pos_connections WHERE provider = 'TOAST'"
            )
        ).mappings()
        return {
            str(row["restaurant_id"]): {
                "client_id": row["client_id"],
                "client_secret": row["client_secret"],
                "access_token": encryption.decrypt_secret(
                    row["access_token"], context="pos_credentials:TOAST:access_token"
                )
                if row["access_token"] is not None
                else None,
                "needs_reconnect": row["needs_reconnect"],
            }
            for row in rows
        }


def archive(engine: Engine, restaurant_id: str) -> None:
    with engine.begin() as db:
        db.execute(
            text("UPDATE restaurants SET archived_at = NOW() WHERE id = :id"),
            {"id": restaurant_id},
        )


def test_each_restaurant_connects_and_sees_only_its_own_connection(
    make_client: Callable[[], TestClient],
    sign_up_owner: Callable[[TestClient, str], dict[str, Any]],
    toast: TokenPerLoginToast,
    migrated_engine: Engine,
) -> None:
    owner = Owner(make_client(), sign_up_owner)
    owner.connect(FIRST)

    owner.pick(owner.second)
    assert owner.client.get(CONNECTION).status_code == 404
    assert owner.login_shown() == 404
    assert owner.client.get(f"{CREDENTIALS}/all").json() == []
    refused = owner.client.post(IMPORTS, json=A_DAY)
    assert (refused.status_code, refused.json()["detail"]) == (
        404,
        "Connect Toast before importing sales.",
    )
    owner.connect(SECOND)
    assert owner.login_shown() | {"id": None} == {
        "id": None,
        "pos_name": "TOAST",
        "client_id": "second-client",
        "needs_reconnect": False,
    }

    owner.pick(owner.first)
    assert owner.login_shown()["client_id"] == "first-client"
    assert [row["client_id"] for row in owner.client.get(f"{CREDENTIALS}/all").json()] == [
        "first-client"
    ]

    saved = saved_logins(migrated_engine)
    assert {key: login["client_id"] for key, login in saved.items()} == {
        owner.first: "first-client",
        owner.second: "second-client",
    }
    assert saved[owner.first]["access_token"] == "first-client-token-1"
    assert saved[owner.second]["access_token"] == "second-client-token-2"
    for restaurant_id, login in ((owner.first, FIRST), (owner.second, SECOND)):
        assert saved[restaurant_id]["client_secret"].startswith(encryption.ENVELOPE_PREFIX)
        assert login["client_secret"] not in saved[restaurant_id]["client_secret"]


def test_each_restaurant_imports_with_its_own_saved_token(
    owner: Owner, toast: TokenPerLoginToast
) -> None:
    assert owner.import_a_day()["status"] == "done"
    assert set(toast.tokens_used) == {"first-client-token-1"}

    toast.tokens_used.clear()
    owner.pick(owner.second)
    assert owner.import_a_day()["status"] == "done"
    assert owner.client.get("/api/pos/toast/menu").status_code == 200

    assert set(toast.tokens_used) == {"second-client-token-2"}
    assert toast.logins == ["first-client", "second-client"]  # only the two connects


def test_a_restaurants_expired_or_rejected_login_never_touches_the_other_one(
    owner: Owner, toast: TokenPerLoginToast, migrated_engine: Engine
) -> None:
    with migrated_engine.begin() as db:
        db.execute(
            text("UPDATE pos_connections SET expires_at = :past WHERE restaurant_id = :id"),
            {"past": datetime.now(UTC) - timedelta(minutes=1), "id": owner.first},
        )
    toast.rejected_clients.add("first-client")

    failed = owner.import_a_day()

    assert failed["status"] == "failed" and "Reconnect Toast" in failed["error"]
    assert owner.login_shown()["needs_reconnect"] is True
    owner.pick(owner.second)
    assert owner.login_shown()["needs_reconnect"] is False
    toast.tokens_used.clear()
    assert owner.import_a_day()["status"] == "done"
    assert set(toast.tokens_used) == {"second-client-token-2"}
    assert toast.logins == ["first-client", "second-client", "first-client"]
    saved = saved_logins(migrated_engine)
    assert (saved[owner.first]["access_token"], saved[owner.first]["needs_reconnect"]) == (
        None,
        True,
    )
    assert saved[owner.second]["access_token"] == "second-client-token-2"


def test_an_archived_restaurants_imports_are_refused_and_its_token_never_read(
    owner: Owner, toast: TokenPerLoginToast, migrated_engine: Engine, api_app: FastAPI
) -> None:
    owner.pick(owner.second)
    second = uuid.UUID(owner.second)
    with Session(migrated_engine) as db:
        # Left running by a request before the archive, as a restart or a retry would resume it.
        running = jobs.create_job(
            db,
            restaurant_id=second,
            provider="TOAST",
            start_date=date(2026, 11, 9),
            end_date=date(2026, 11, 9),
        )
        db.commit()
    assert owner.client.delete("/api/restaurant").status_code == 200

    assert owner.client.post(IMPORTS, json=A_DAY).status_code == 403
    # Every POS credential and connection route refuses the archived restaurant.
    for response in (
        owner.client.get(CONNECTION),
        owner.client.put(CONNECTION, json={"client_id": "new-client", "client_secret": "new"}),
        owner.client.delete(CONNECTION),
        owner.client.get(CREDENTIALS, params={"pos_name": "TOAST"}),
        owner.client.get(f"{CREDENTIALS}/all"),
    ):
        assert response.status_code == 403
        assert "second-client" not in response.text

    import_service.run_import(
        api_app.state.session_factory, job_id=running.id, restaurant_id=second
    )
    with Session(migrated_engine) as db:
        stopped = jobs.get_job(db, job_id=running.id, restaurant_id=second)
        assert stopped is not None
        assert (stopped.status, stopped.error) == ("failed", import_service.ARCHIVED_ERROR)
        with pytest.raises(import_service.RestaurantArchivedError):
            import_service.retry_import(db, restaurant_id=second, job_id=running.id)
        with pytest.raises(import_service.RestaurantArchivedError):
            import_service.start_import(
                db, restaurant_id=second, start_date=None, end_date=None, now=datetime.now(UTC)
            )
        with pytest.raises(toast_tokens.ToastNotConnectedError):
            toast_tokens.connected_toast_adapter(db, second, currency="USD")
    assert toast.tokens_used == []
    assert toast.logins == ["first-client", "second-client"]
    # Archiving keeps the data; the first restaurant keeps working.
    assert saved_logins(migrated_engine)[owner.second]["client_id"] == "second-client"
    owner.pick(owner.first)
    assert owner.import_a_day()["status"] == "done"
