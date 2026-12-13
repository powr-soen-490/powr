# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Shared pytest fixtures."""

import os
import uuid
from collections.abc import Callable, Iterator
from typing import Any, Protocol
from urllib.parse import unquote

import httpx2
import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.exc import ProgrammingError

# Read before the default below is applied: only a DATABASE_URL provided by the caller
# (CI, or a developer exporting it) points at a real database for integration tests.
INTEGRATION_DATABASE_URL = os.environ.get("DATABASE_URL")

# app.main builds the module-level app at import time, which requires a database URL.
# Creating the engine does not connect, so a placeholder is enough for unit tests.
UNIT_TEST_DATABASE_URL = "postgresql://powr:powr@localhost:5432/powr_test"
os.environ.setdefault("DATABASE_URL", UNIT_TEST_DATABASE_URL)

from app.core import security  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.core.database import migrate_up  # noqa: E402
from app.integrations.email.fake import FakeEmailSender  # noqa: E402
from app.main import create_app  # noqa: E402
from app.modules.email import service as email_service  # noqa: E402

# Meets the password policy; used by sign_up_owner.
TEST_PASSWORD = "Str0ng!Password"


TOAST_API_DOMAIN = "toasttab.com"
PLATFORM_ADMIN_EMAIL = "team@powr.example.com"


class KitchenManagerFactory(Protocol):
    def __call__(
        self,
        owner: TestClient,
        email: str,
        restaurant_id: str,
        *,
        existing_client: TestClient | None = None,
    ) -> tuple[TestClient, str]: ...


def _refuse_toast(request: httpx2.Request) -> None:
    host = request.url.host
    if host == TOAST_API_DOMAIN or host.endswith(f".{TOAST_API_DOMAIN}"):
        raise RuntimeError(f"Tests must not call the real Toast API ({request.url}).")


@pytest.fixture(autouse=True)
def reset_invite_accept_limit() -> Iterator[None]:
    """Each test starts with no failed invite accepts recorded (the tracker lives in memory)."""
    security._failed_invite_accepts.clear()
    yield
    security._failed_invite_accepts.clear()


@pytest.fixture(autouse=True)
def block_real_toast_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fails any test that sends a real request to Toast; tests use saved responses instead.

    Both the synchronous and asynchronous httpx2 transports are guarded. Clients built on
    another HTTP library (requests, urllib) are not.
    """
    send = httpx2.HTTPTransport.handle_request
    send_async = httpx2.AsyncHTTPTransport.handle_async_request

    def guarded(transport: httpx2.HTTPTransport, request: httpx2.Request) -> httpx2.Response:
        _refuse_toast(request)
        return send(transport, request)

    async def guarded_async(
        transport: httpx2.AsyncHTTPTransport, request: httpx2.Request
    ) -> httpx2.Response:
        _refuse_toast(request)
        return await send_async(transport, request)

    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", guarded)
    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", guarded_async)


@pytest.fixture(autouse=True)
def email_outbox(monkeypatch: pytest.MonkeyPatch) -> FakeEmailSender:
    """Every test sends email to a fresh fake sender, never to a real provider.

    Tests read ``email_outbox.sent`` to check which emails went out.
    """
    outbox = FakeEmailSender()
    monkeypatch.setattr(email_service, "get_email_sender", lambda: outbox)
    return outbox


@pytest.fixture
def settings() -> Settings:
    return Settings(_env_file=None, database_url=UNIT_TEST_DATABASE_URL)


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def integration_database_url() -> str:
    if INTEGRATION_DATABASE_URL is None:
        pytest.skip("DATABASE_URL is not set; integration tests need a running PostgreSQL")
    return INTEGRATION_DATABASE_URL


@pytest.fixture
def scratch_engine(integration_database_url: str) -> Iterator[Engine]:
    """An empty throwaway database on the DATABASE_URL server, dropped after the test.

    Tests can create, delete and migrate freely without touching a developer's own data.
    """
    name = f"powr_test_{uuid.uuid4().hex[:12]}"
    server = create_engine(integration_database_url, isolation_level="AUTOCOMMIT")
    try:
        with server.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{name}"'))
    except ProgrammingError as error:
        server.dispose()
        if isinstance(error.orig, psycopg.errors.InsufficientPrivilege):
            message = "the DATABASE_URL user cannot create a scratch database"
            # A skip would let CI pass without running these tests.
            if os.environ.get("CI"):
                pytest.fail(message)
            pytest.skip(message)
        raise
    scratch = create_engine(make_url(integration_database_url).set(database=name))
    try:
        yield scratch
    finally:
        scratch.dispose()
        with server.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        server.dispose()


@pytest.fixture
def migrated_engine(scratch_engine: Engine) -> Engine:
    migrate_up(scratch_engine)
    return scratch_engine


@pytest.fixture
def api_app(migrated_engine: Engine) -> FastAPI:
    url = migrated_engine.url.render_as_string(hide_password=False)
    return create_app(Settings(_env_file=None, database_url=url))


@pytest.fixture
def make_client(api_app: FastAPI) -> Iterator[Callable[[], TestClient]]:
    """Each client keeps its own cookies, so each one is a separate browser session."""
    clients: list[TestClient] = []

    def make() -> TestClient:
        client = TestClient(api_app)
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.close()


@pytest.fixture
def platform_admin(make_client: Callable[[], TestClient], migrated_engine: Engine) -> TestClient:
    """A signed-in powr team member (no restaurant), for approval-flow integration tests."""
    client = make_client()
    response = client.post("/api/auth/signup", json=signup_payload(PLATFORM_ADMIN_EMAIL))
    assert response.status_code == 201, response.text
    with migrated_engine.begin() as connection:
        connection.execute(
            text("UPDATE users SET is_platform_admin = TRUE WHERE email = :email"),
            {"email": PLATFORM_ADMIN_EMAIL},
        )
    return client


@pytest.fixture
def add_kitchen_manager(
    make_client: Callable[[], TestClient],
    platform_admin: TestClient,
    email_outbox: FakeEmailSender,
) -> KitchenManagerFactory:
    """Request, approve and accept an invite for a restaurant's kitchen manager."""

    def add(
        owner: TestClient,
        email: str,
        restaurant_id: str,
        *,
        existing_client: TestClient | None = None,
    ) -> tuple[TestClient, str]:
        requested = owner.post("/api/invites", json={"email": email})
        assert requested.status_code == 201, requested.text
        request_id = requested.json()["id"]
        approved = platform_admin.post(f"/api/admin/access-requests/{request_id}/approve")
        assert approved.status_code == 200, approved.text

        message = [item for item in email_outbox.sent if item.to == email][-1]
        token = unquote(message.text.split("token=", 1)[1].split()[0])
        manager = existing_client or make_client()
        if existing_client is None:
            signed_up = manager.post("/api/auth/signup", json=signup_payload(email))
            assert signed_up.status_code == 201, signed_up.text
            user_id = signed_up.json()["user_id"]
        else:
            user_id = manager.get("/api/auth/me").json()["user_id"]
        joined = manager.post("/api/invites/join", json={"token": token})
        assert joined.status_code == 201, joined.text
        if existing_client is None:
            selected = manager.put(
                "/api/auth/current-restaurant", json={"restaurant_id": restaurant_id}
            )
            assert selected.status_code == 200, selected.text
        return manager, user_id

    return add


def signup_payload(email: str, **overrides: Any) -> dict[str, Any]:
    """A valid /api/auth/signup body for this email."""
    return {
        "first_name": "John",
        "last_name": "Doe",
        "email": email,
        "password": TEST_PASSWORD,
        "eula_accepted": True,
        **overrides,
    }


def restaurant_payload(name: str, **overrides: Any) -> dict[str, Any]:
    """A valid POST /api/restaurants body for this name."""
    return {"name": name, "time_zone": "America/Toronto", "currency": "CAD", **overrides}


@pytest.fixture
def sign_up_owner() -> Callable[[TestClient, str], dict[str, Any]]:
    """Signs up a user who owns one new restaurant, picked as the session's current restaurant.

    Returns the /api/auth/me body; the client keeps the session cookie. Sign-up creates only the
    user, so the restaurant is created afterwards through POST /api/restaurants, as the
    onboarding flow does.
    """

    def sign_up(client: TestClient, email: str) -> dict[str, Any]:
        response = client.post("/api/auth/signup", json=signup_payload(email))
        assert response.status_code == 201, response.text
        created = client.post("/api/restaurants", json=restaurant_payload(f"Restaurant of {email}"))
        assert created.status_code == 201, created.text
        picked = client.put(
            "/api/auth/current-restaurant", json={"restaurant_id": created.json()["id"]}
        )
        assert picked.status_code == 200, picked.text
        body: dict[str, Any] = picked.json()
        return body

    return sign_up
