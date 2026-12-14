# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Unit tests for issue #234: an owner's request from the landing page is validated, saved as
'pending' (Toast) or 'waitlist' (any other POS), and answered with the same 202 whether or not
it was saved."""

from collections.abc import Iterator
from typing import Any
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.access_requests import repository, service

URL = "/api/access-requests"


def form(**changes: Any) -> service.OwnerRequestForm:
    values: dict[str, Any] = {
        "name": "John Pappas",
        "email": " John@Mykonos.example.com ",
        "restaurant_name": "Mykonos Grill",
        "city": "Montreal",
        "pos": "toast",
        "website": None,
        "note": None,
    }
    values.update(changes)
    return service.OwnerRequestForm(**values)


def payload(**changes: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "name": "John Pappas",
        "email": "john@mykonos.example.com",
        "restaurant_name": "Mykonos Grill",
        "city": "Montreal",
        "pos": "toast",
        "website": None,
        "note": None,
        "company_fax": "",
    }
    values.update(changes)
    return values


@pytest.fixture
def unknown_email(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """No account and no request for the email yet; returns the insert mock."""
    monkeypatch.setattr(repository, "account_exists", lambda *_args: False)
    monkeypatch.setattr(repository, "find_owner_request", lambda *_args: None)
    insert = Mock(return_value=uuid4())
    monkeypatch.setattr(repository, "insert_owner_request", insert)
    return insert


@pytest.mark.parametrize(("pos", "status"), [("toast", "pending"), ("other", "waitlist")])
def test_a_request_is_pending_for_toast_and_waitlisted_otherwise(
    unknown_email: Mock, pos: str, status: str
) -> None:
    db = Mock(spec=Session)

    request_id = service.request_owner_access(db, form(pos=pos, website="", note="Call me"))

    assert request_id == unknown_email.return_value
    unknown_email.assert_called_once_with(
        db,
        email="john@mykonos.example.com",
        status=status,
        requester_name="John Pappas",
        restaurant_name="Mykonos Grill",
        city="Montreal",
        pos=pos,
        website=None,
        note="Call me",
    )
    db.commit.assert_called_once()


def test_an_email_with_an_account_saves_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(repository, "account_exists", lambda *_args: True)
    insert = Mock()
    monkeypatch.setattr(repository, "insert_owner_request", insert)

    assert service.request_owner_access(Mock(spec=Session), form()) is None
    insert.assert_not_called()


def test_an_email_with_a_request_saves_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(repository, "account_exists", lambda *_args: False)
    monkeypatch.setattr(
        repository, "find_owner_request", lambda *_args: {"id": uuid4(), "status": "pending"}
    )
    insert = Mock()
    monkeypatch.setattr(repository, "insert_owner_request", insert)

    assert service.request_owner_access(Mock(spec=Session), form()) is None
    insert.assert_not_called()


def test_a_database_failure_is_rolled_back() -> None:
    db = Mock(spec=Session)
    db.execute.side_effect = OperationalError("SELECT 1", {}, Exception("connection lost"))

    with pytest.raises(service.AccessRequestStorageError):
        service.request_owner_access(db, form())

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    """No one signed in: the endpoint is public."""
    app.dependency_overrides[get_db] = lambda: Mock(spec=Session)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.mark.parametrize("saved", [True, False])
def test_the_answer_is_the_same_whether_or_not_it_was_saved(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, saved: bool
) -> None:
    received: list[service.OwnerRequestForm] = []

    def request_owner_access(_db: Session, sent: service.OwnerRequestForm) -> object:
        received.append(sent)
        return uuid4() if saved else None

    monkeypatch.setattr(service, "request_owner_access", request_owner_access)

    response = client.post(URL, json=payload(name="  John Pappas  ", pos="other"))

    assert response.status_code == 202
    assert response.content == b""
    assert received[0].name == "John Pappas"
    assert received[0].pos == "other"


@pytest.mark.parametrize(
    "changes",
    [
        {"email": "not-an-email"},
        {"name": "   "},
        {"city": ""},
        {"restaurant_name": "x" * 201},
        {"pos": "square"},
        {"note": "x" * 2001},
        {"role": "platform_admin"},
    ],
)
def test_invalid_fields_are_refused(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, changes: dict[str, Any]
) -> None:
    called = Mock()
    monkeypatch.setattr(service, "request_owner_access", called)

    response = client.post(URL, json=payload(**changes))

    assert response.status_code == 422
    called.assert_not_called()


def test_a_missing_field_is_refused(client: TestClient) -> None:
    body = payload()
    del body["city"]

    assert client.post(URL, json=body).status_code == 422
