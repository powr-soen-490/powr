# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Unit tests for the sign-up rules and their database failures (modules/auth/service.py)."""

from collections.abc import Callable
from typing import Any
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.modules.auth import repository, service
from app.schemas.auth import SignupRequest

PHONE = "+1 514 555 0100"
ADDRESS = "123 Rue Sainte-Catherine, Montréal"

VALID: dict[str, Any] = {
    "first_name": "John",
    "last_name": "Doe",
    "email": "john@example.com",
    "password": "Str0ng!Password",
    "phone_number": PHONE,
    "address": ADDRESS,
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
        ({"first_name": "   "}, "First name cannot be blank"),
        ({"last_name": ""}, "Last name cannot be blank"),
        ({"password": "short"}, "at least 8 characters"),
        ({"phone_number": "not a number"}, "Enter a valid phone number."),
        ({"phone_number": "123456"}, "Enter a valid phone number."),
        ({"phone_number": "+1 514 555 0100 0100 0100"}, "Enter a valid phone number."),
    ],
)
def test_policy_errors_are_raised_before_touching_the_database(
    overrides: dict[str, Any], message: str
) -> None:
    with pytest.raises(service.SignupPolicyError, match=message) as error:
        service.sign_up(None, **{**VALID, **overrides})  # type: ignore[arg-type]
    assert str(overrides.get("phone_number", PHONE)) not in str(error.value)


def test_a_taken_email_becomes_account_exists_before_anything_else_is_written() -> None:
    db = EmailTakenSession()
    with pytest.raises(service.AccountExistsError):
        service.sign_up(db, **VALID)  # type: ignore[arg-type]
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
        service.sign_up(db, **VALID)  # type: ignore[arg-type]
    assert db.rolled_back
    assert "Database error during sign-up transaction" in caplog.text
    assert PHONE not in caplog.text and ADDRESS not in caplog.text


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
            service.purge_expired_auth_records,
            {"login_window_seconds": 60},
            "deleting expired auth records",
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


def test_phone_number_and_address_are_left_out_of_reprs() -> None:
    profile = service.Profile("John", "Doe", phone_number=PHONE, address=ADDRESS)
    row = repository.ProfileRow("John", "Doe", phone_number=PHONE, address=ADDRESS)
    request = SignupRequest(**VALID)
    login = repository.LoginRow(uuid4(), "john@example.com", "$argon2id$hash", None, None, "John")

    for text in (repr(profile), repr(row), repr(request)):
        assert "John" in text
        assert PHONE not in text and ADDRESS not in text
    assert "Str0ng!Password" not in repr(request)
    assert "$argon2id$hash" not in repr(login)
