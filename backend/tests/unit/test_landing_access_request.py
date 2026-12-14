# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Unit tests for issue #234: an owner's request from the landing page is validated, saved as
'pending' (Toast) or 'waitlist' (any other POS), and answered with the same 202 whether or not
it was saved. A filled-in honeypot is dropped, each client IP is rate limited, and a saved
request gets a "request received" email."""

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

    saved = service.request_owner_access(db, form(pos=pos, website="", note="Call me"))

    assert saved == service.SavedOwnerRequest(
        id=unknown_email.return_value,
        email="john@mykonos.example.com",
        waitlist=pos == "other",
    )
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


def test_a_filled_honeypot_saves_nothing(unknown_email: Mock) -> None:
    db = Mock(spec=Session)

    assert service.request_owner_access(db, form(honeypot="555-0100")) is None
    unknown_email.assert_not_called()
    db.execute.assert_not_called()


def test_a_blank_honeypot_is_not_a_bot(unknown_email: Mock) -> None:
    assert service.request_owner_access(Mock(spec=Session), form(honeypot="  ")) is not None
    unknown_email.assert_called_once()


@pytest.mark.parametrize("allowed", [True, False])
def test_the_limit_is_counted_per_client_ip(monkeypatch: pytest.MonkeyPatch, allowed: bool) -> None:
    db = Mock(spec=Session)
    take = Mock(return_value=allowed)
    monkeypatch.setattr(repository, "take_attempt", take)
    monkeypatch.setattr(repository, "prune_expired_limits", Mock())

    if allowed:
        service.allow_owner_request(db, "192.0.2.7", limit=10, window_seconds=3600)
    else:
        with pytest.raises(service.TooManyRequestsError):
            service.allow_owner_request(db, "192.0.2.7", limit=10, window_seconds=3600)

    take.assert_called_once_with(db, "owner-request-ip:192.0.2.7", 10, 3600)
    # The attempt is kept even when it is refused, so the count is never rolled back.
    db.commit.assert_called_once()


@pytest.mark.parametrize("waitlist", [False, True])
def test_the_request_received_email_says_what_happens_next(
    monkeypatch: pytest.MonkeyPatch, waitlist: bool
) -> None:
    send = Mock(return_value=True)
    monkeypatch.setattr(service, "send_email", send)
    saved = service.SavedOwnerRequest(uuid4(), "john@mykonos.example.com", waitlist)

    assert service.send_request_received(saved) is True
    send.assert_called_once_with(
        "john@mykonos.example.com",
        "request_received",
        {"waitlist": waitlist},
    )


def test_a_database_failure_is_rolled_back() -> None:
    db = Mock(spec=Session)
    db.execute.side_effect = OperationalError("SELECT 1", {}, Exception("connection lost"))

    with pytest.raises(service.AccessRequestStorageError):
        service.request_owner_access(db, form())

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


@pytest.fixture
def client(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """No one signed in: the endpoint is public. Every request is within the limit."""
    monkeypatch.setattr(service, "allow_owner_request", lambda *_a, **_k: None)
    app.dependency_overrides[get_db] = lambda: Mock(spec=Session)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.mark.parametrize("saved", [True, False])
def test_the_answer_is_the_same_whether_or_not_it_was_saved(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, saved: bool
) -> None:
    received: list[service.OwnerRequestForm] = []
    request = service.SavedOwnerRequest(uuid4(), "j@example.com", True)

    def request_owner_access(
        _db: Session, sent: service.OwnerRequestForm
    ) -> service.SavedOwnerRequest | None:
        received.append(sent)
        return request if saved else None

    monkeypatch.setattr(service, "request_owner_access", request_owner_access)
    send = Mock(return_value=True)
    monkeypatch.setattr(service, "send_request_received", send)

    body = payload(name="  John Pappas  ", pos="other", company_fax="bot")
    response = client.post(URL, json=body)

    assert response.status_code == 202
    assert response.content == b""
    assert received[0].name == "John Pappas"
    assert received[0].pos == "other"
    assert received[0].honeypot == "bot"
    # Only a saved request gets the email, after the response.
    if saved:
        send.assert_called_once_with(request)
    else:
        send.assert_not_called()


def test_too_many_requests_get_429(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise service.TooManyRequestsError

    monkeypatch.setattr(service, "allow_owner_request", refuse)
    saved = Mock()
    monkeypatch.setattr(service, "request_owner_access", saved)

    response = client.post(URL, json=payload())

    assert response.status_code == 429
    assert response.json() == {"detail": "Too many requests. Please try again later."}
    saved.assert_not_called()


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
