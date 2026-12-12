# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Unit tests for issue #220: the Access requests endpoints turn service errors into safe
HTTP responses."""

from collections.abc import Iterator
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.auth import SignedInUser, get_signed_in_user
from app.core.database import get_db
from app.modules.access_requests import service

ADMIN = SignedInUser(uuid4(), "team@powr.example.com", None, None, None, is_platform_admin=True)
BASE = "/api/admin/access-requests"


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    app.dependency_overrides[get_signed_in_user] = lambda: ADMIN
    app.dependency_overrides[get_db] = lambda: Mock(spec=Session)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_a_storage_error_is_a_generic_500(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_args: object, **_kwargs: object) -> None:
        raise service.AccessRequestStorageError

    monkeypatch.setattr(service, "list_requests", fail)

    response = client.get(BASE)

    assert response.status_code == 500
    assert response.json() == {"detail": "Could not save the access request. Please try again."}
