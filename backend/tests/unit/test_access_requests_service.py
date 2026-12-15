# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Unit tests for issue #220: a database failure while deciding an access request is rolled
back and reported as a storage error, never a half-made decision."""

from datetime import UTC, datetime
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.modules.access_requests import repository, service
from app.modules.invites import service as invites_service

DOWN = OperationalError("SELECT 1", {}, Exception("connection lost"))


def failing_db() -> Mock:
    db = Mock(spec=Session)
    db.execute.side_effect = DOWN
    return db


def test_a_failed_decision_is_rolled_back() -> None:
    db = failing_db()

    with pytest.raises(service.AccessRequestStorageError):
        service.approve(db, admin_id=uuid4(), request_id=uuid4())

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_a_failed_read_is_a_storage_error() -> None:
    with pytest.raises(service.AccessRequestStorageError):
        service.list_requests(failing_db())


def test_kitchen_manager_request_is_pending_and_normalizes_the_email(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    request_id = uuid4()
    owner_id = uuid4()
    restaurant_id = uuid4()
    row = {
        "id": request_id,
        "role": "kitchen_manager",
        "email": "manager@example.com",
        "status": "pending",
        "restaurant_id": restaurant_id,
        "restaurant_name": "Mykonos Grill",
        "requested_by_email": "owner@example.com",
        "decided_by_email": None,
        "decided_at": None,
        "created_at": datetime.now(UTC),
        "invite_expires_at": None,
        "invite_accepted_at": None,
        "requester_name": None,
        "city": None,
        "pos": None,
        "website": None,
        "note": None,
    }
    db = Mock(spec=Session)
    monkeypatch.setattr(invites_service, "is_member", lambda *_args: False)
    monkeypatch.setattr(repository, "find_pending_manager_request", lambda *_a, **_k: None)
    insert = Mock(return_value=request_id)
    monkeypatch.setattr(repository, "insert_request", insert)
    monkeypatch.setattr(repository, "get_request", lambda *_args: row)

    request = service.request_kitchen_manager(
        db, owner_id=owner_id, restaurant_id=restaurant_id, email=" Manager@Example.com "
    )

    assert (request.id, request.status, request.email) == (
        request_id,
        "pending",
        "manager@example.com",
    )
    insert.assert_called_once_with(
        db,
        role="kitchen_manager",
        email="manager@example.com",
        restaurant_id=restaurant_id,
        status="pending",
        requested_by=owner_id,
    )
    db.commit.assert_called_once()


def test_duplicate_pending_request_is_returned_without_creating_another(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    request_id = uuid4()
    restaurant_id = uuid4()
    row = {
        "id": request_id,
        "role": "kitchen_manager",
        "email": "manager@example.com",
        "status": "pending",
        "restaurant_id": restaurant_id,
        "restaurant_name": "Mykonos Grill",
        "requested_by_email": "owner@example.com",
        "decided_by_email": None,
        "decided_at": None,
        "created_at": datetime.now(UTC),
        "invite_expires_at": None,
        "invite_accepted_at": None,
        "requester_name": None,
        "city": None,
        "pos": None,
        "website": None,
        "note": None,
    }
    db = Mock(spec=Session)
    monkeypatch.setattr(invites_service, "is_member", lambda *_args: False)
    monkeypatch.setattr(repository, "find_pending_manager_request", lambda *_a, **_k: request_id)
    insert = Mock()
    monkeypatch.setattr(repository, "insert_request", insert)
    monkeypatch.setattr(repository, "get_request", lambda *_args: row)

    result = service.request_kitchen_manager(
        db, owner_id=uuid4(), restaurant_id=restaurant_id, email="manager@example.com"
    )

    assert result.id == request_id
    insert.assert_not_called()
    db.commit.assert_called_once()


def test_kitchen_manager_request_rejects_an_existing_member(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = Mock(spec=Session)
    monkeypatch.setattr(invites_service, "is_member", lambda *_args: True)
    insert = Mock()
    monkeypatch.setattr(repository, "insert_request", insert)

    with pytest.raises(service.AlreadyMemberError):
        service.request_kitchen_manager(
            db, owner_id=uuid4(), restaurant_id=uuid4(), email="manager@example.com"
        )

    insert.assert_not_called()
    db.rollback.assert_called_once()
    db.commit.assert_not_called()
