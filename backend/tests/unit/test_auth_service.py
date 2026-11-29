# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Unit tests for the sign-up rules and their database failures (modules/auth/service.py)."""

from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError

from app.modules.auth import service

VALID: dict[str, Any] = {
    "restaurant_name": "Mykonos Grill",
    "email": "john@example.com",
    "password": "Str0ng!Password",
    "eula_accepted": True,
    "eula_version": "1.0",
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


def test_a_duplicate_email_race_becomes_account_exists_and_rolls_back() -> None:
    db = FailingSession(IntegrityError("INSERT", {}, Exception("duplicate key")))
    with pytest.raises(service.AccountExistsError):
        service.sign_up_owner(db, **VALID)  # type: ignore[arg-type]
    assert db.rolled_back


def test_a_database_failure_becomes_a_storage_error_and_rolls_back() -> None:
    db = FailingSession(OperationalError("SELECT 1", {}, Exception("database is down")))
    with pytest.raises(service.AuthStorageError):
        service.sign_up_owner(db, **VALID)  # type: ignore[arg-type]
    assert db.rolled_back


def test_email_is_normalized() -> None:
    assert service.normalize_email("  John@Example.COM ") == "john@example.com"
