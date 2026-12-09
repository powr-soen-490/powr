# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Unit tests for issue #220: a database failure while deciding an access request is rolled
back and reported as a storage error, never a half-made decision."""

from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.modules.access_requests import service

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
