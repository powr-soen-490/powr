# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for how sign-up (modules/auth/service.py) reports database outcomes:
a concurrent sign-up with the same email is "account exists", every other constraint failure
is a storage error."""

import threading
import time
from typing import Any

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.modules.auth import repository, service

EMAIL = "john@example.com"
SIGN_UP: dict[str, Any] = {
    "first_name": "John",
    "last_name": "Doe",
    "email": EMAIL,
    "password": "Str0ng!Password",
    "eula_accepted": True,
    "eula_version": "1.1",
}


def count(engine: Engine, table: str) -> int:
    with engine.connect() as connection:
        return int(connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one())


def wait_for_a_blocked_query(engine: Engine, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    with engine.connect() as connection:
        while time.monotonic() < deadline:
            waiting = connection.execute(
                text("SELECT count(*) FROM pg_locks WHERE NOT granted")
            ).scalar_one()
            if waiting:
                return
            time.sleep(0.05)
    pytest.fail("the second sign-up never waited on the first")


def test_a_concurrent_sign_up_with_the_same_email_is_account_exists(
    migrated_engine: Engine,
) -> None:
    outcome: list[BaseException | None] = []

    def second_sign_up() -> None:
        with Session(migrated_engine) as db:
            try:
                service.sign_up(db, **SIGN_UP)
                outcome.append(None)
            except BaseException as exc:  # handed back to the test thread
                outcome.append(exc)

    profile = repository.ProfileRow("John", "Doe", phone_number=None, address=None)
    with Session(migrated_engine) as first:
        repository.insert_user(first, EMAIL, "x", profile)  # holds the email, not yet committed
        second = threading.Thread(target=second_sign_up)
        second.start()
        wait_for_a_blocked_query(migrated_engine)
        first.commit()
        second.join(timeout=10)

    assert len(outcome) == 1
    assert isinstance(outcome[0], service.AccountExistsError)
    assert count(migrated_engine, "users") == 1
    assert count(migrated_engine, "restaurants") == 0


def test_another_constraint_failure_is_a_storage_error_not_account_exists(
    migrated_engine: Engine,
) -> None:
    # eula_acceptances.eula_version is VARCHAR(50)
    with Session(migrated_engine) as db, pytest.raises(service.AuthStorageError):
        service.sign_up(db, **{**SIGN_UP, "eula_version": "1" * 51})

    assert count(migrated_engine, "users") == 0
