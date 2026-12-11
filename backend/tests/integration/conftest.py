# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Fixtures shared by the integration tests (the root conftest.py holds the database ones)."""

from collections.abc import Callable, Iterator
from typing import Any
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text

from app.core.database import migrate_up
from app.integrations.email.fake import FakeEmailSender
from tests.conftest import signup_payload


@pytest.fixture
def migrated(scratch_engine: Engine) -> Iterator[Connection]:
    """A connection to a throwaway database with every schema script applied."""
    migrate_up(scratch_engine)
    with scratch_engine.connect() as connection:
        yield connection


@pytest.fixture
def vendors_page_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Turns on the page_inventory flag that guards /api/vendors, without Flagsmith."""
    monkeypatch.setattr("app.core.feature_flags.is_feature_enabled", lambda _flag, _settings: True)


@pytest.fixture
def platform_admin(make_client: Callable[[], TestClient], migrated_engine: Engine) -> TestClient:
    admin = make_client()
    email = "team@powr.example.com"
    response = admin.post("/api/auth/signup", json=signup_payload(email))
    assert response.status_code == 201, response.text
    with migrated_engine.begin() as connection:
        connection.execute(
            text("UPDATE users SET is_platform_admin = TRUE WHERE email = :email"),
            {"email": email},
        )
    return admin


@pytest.fixture
def approved_invite(
    platform_admin: TestClient,
    migrated_engine: Engine,
    email_outbox: FakeEmailSender,
) -> Callable[[TestClient, str], dict[str, Any]]:
    """Queues a kitchen-manager request, approves it, and returns the emailed invite."""

    def create(owner: TestClient, email: str) -> dict[str, Any]:
        pending = owner.post("/api/invites", json={"email": email})
        assert pending.status_code == 201, pending.text
        request = pending.json()
        approved = platform_admin.post(f"/api/admin/access-requests/{request['id']}/approve")
        assert approved.status_code == 200, approved.text

        message = [item for item in email_outbox.sent if item.to == email.lower()][-1]
        token = unquote(message.text.split("token=", 1)[1].split()[0])
        with migrated_engine.connect() as connection:
            invite_id = connection.execute(
                text("SELECT invite_id FROM access_requests WHERE id = :id"),
                {"id": request["id"]},
            ).scalar_one()
            expires_at = connection.execute(
                text("SELECT expires_at FROM invites WHERE id = :id"),
                {"id": invite_id},
            ).scalar_one()
        return {
            "email": email.lower(),
            "role": "kitchen_manager",
            "token": token,
            "invite_id": str(invite_id),
            "expires_at": expires_at,
            "accept_path": f"/accept-invite?token={token}",
        }

    return create
