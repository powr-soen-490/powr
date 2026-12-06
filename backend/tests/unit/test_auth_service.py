# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Unit tests for the sign-up rules and their database failures (modules/auth/service.py)."""

from collections.abc import Callable
from typing import Any
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.modules.auth import service

VALID: dict[str, Any] = {
    "restaurant_name": "Mykonos Grill",
    "email": "john@example.com",
    "password": "Str0ng!Password",
    "eula_accepted": True,
    "eula_version": "1.1",
}


class FailingSession:
    """A session whose first query raises ``error``, as if the database refused it."""

    def __init__(self, error: Exception) -> None:
        self.error = error
        self.rolled_back = False

    def execute(self, *args: object, **kwargs: object) -> None:
        raise self.error

    def rollback(self) -> None:
        self.rolled_back = True


class NoRowResult:
    def first(self) -> None:
        return None


class EmailTakenSession:
    """A session whose user insert returns no row, as ON CONFLICT DO NOTHING does."""

    def __init__(self) -> None:
        self.statements = 0
        self.rolled_back = False

    def execute(self, *args: object, **kwargs: object) -> NoRowResult:
        self.statements += 1
        return NoRowResult()

    def rollback(self) -> None:
        self.rolled_back = True


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"eula_accepted": False}, "EULA"),
        ({"restaurant_name": "   "}, "Restaurant name cannot be blank"),
        ({"password": "short"}, "at least 8 characters"),
    ],
)
def test_policy_errors_are_raised_before_touching_the_database(
    overrides: dict[str, Any], message: str
) -> None:
    with pytest.raises(service.SignupPolicyError, match=message):
        service.sign_up_owner(None, **{**VALID, **overrides})  # type: ignore[arg-type]


def test_a_taken_email_becomes_account_exists_before_anything_else_is_written() -> None:
    db = EmailTakenSession()
    with pytest.raises(service.AccountExistsError):
        service.sign_up_owner(db, **VALID)  # type: ignore[arg-type]
    assert db.statements == 1
    assert db.rolled_back


@pytest.mark.parametrize(
    "error",
    [
        IntegrityError("INSERT", {}, Exception("violates foreign key constraint")),
        OperationalError("SELECT 1", {}, Exception("database is down")),
    ],
)
def test_a_database_failure_becomes_a_logged_storage_error_and_rolls_back(
    error: Exception, caplog: pytest.LogCaptureFixture
) -> None:
    db = FailingSession(error)
    with pytest.raises(service.AuthStorageError):
        service.sign_up_owner(db, **VALID)  # type: ignore[arg-type]
    assert db.rolled_back
    assert "Database error during sign-up transaction" in caplog.text


def test_email_is_normalized() -> None:
    assert service.normalize_email("  John@Example.COM ") == "john@example.com"


@pytest.mark.parametrize(
    ("operation", "kwargs", "message"),
    [
        (
            service.login_is_rate_limited,
            {
                "client_ip": "127.0.0.1",
                "email": "john@example.com",
                "max_attempts": 5,
                "window_seconds": 60,
            },
            "checking login rate limit",
        ),
        (
            service.record_failed_login,
            {"client_ip": "127.0.0.1", "email": "john@example.com", "window_seconds": 60},
            "recording failed login",
        ),
        (
            service.clear_failed_logins,
            {"client_ip": "127.0.0.1", "email": "john@example.com"},
            "clearing failed logins",
        ),
        (
            service.revoke_session,
            {"token": "token", "max_age_seconds": 60},
            "revoking session",
        ),
    ],
)
def test_auth_state_database_failure_rolls_back(
    operation: Callable[..., object],
    kwargs: dict[str, object],
    message: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    db = MagicMock(spec=Session)
    error = OperationalError("SELECT", {}, Exception("database is down"))
    db.execute.side_effect = error

    with pytest.raises(service.AuthStorageError) as raised:
        operation(db, **kwargs)

    assert raised.value.__cause__ is error
    db.rollback.assert_called_once()
    db.commit.assert_not_called()
    assert message in caplog.text
