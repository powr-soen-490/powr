# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #205: a user's phone number and address never appear in logs or
error messages, including database errors logged with their traceback."""

import logging
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tests.conftest import TEST_PASSWORD, signup_payload

ClientFactory = Callable[[], TestClient]

EMAIL = "john@example.com"
PHONE = "+1 514 555 0199"
ADDRESS = "4821 Boulevard Saint-Laurent, Montréal"


def assert_private(*texts: str) -> None:
    for text_ in texts:
        assert PHONE not in text_
        assert "5145550199" not in text_.replace(" ", "")
        assert ADDRESS not in text_


def test_signing_up_and_logging_in_logs_neither(
    make_client: ClientFactory, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    client = make_client()

    signup = client.post(
        "/api/auth/signup", json=signup_payload(EMAIL, phone_number=PHONE, address=ADDRESS)
    )
    login = client.post("/api/auth/login", json={"email": EMAIL, "password": TEST_PASSWORD})
    duplicate = make_client().post(
        "/api/auth/signup", json=signup_payload(EMAIL, phone_number=PHONE, address=ADDRESS)
    )

    assert (signup.status_code, login.status_code, duplicate.status_code) == (201, 200, 409)
    assert_private(caplog.text, duplicate.text)


def test_a_database_error_during_sign_up_logs_neither(
    make_client: ClientFactory, migrated_engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    # A constraint only this test adds, so the insert that carries both values fails for real.
    with migrated_engine.begin() as connection:
        connection.execute(
            text("ALTER TABLE users ADD CONSTRAINT test_refuse CHECK (first_name <> 'Refused')")
        )
    caplog.set_level(logging.DEBUG)

    response = make_client().post(
        "/api/auth/signup",
        json=signup_payload(EMAIL, first_name="Refused", phone_number=PHONE, address=ADDRESS),
    )

    assert response.status_code == 500
    assert "Database error during sign-up transaction" in caplog.text
    assert "test_refuse" in caplog.text  # the traceback is logged, just without the values
    assert_private(caplog.text, response.text)


def test_validation_errors_do_not_repeat_the_values(
    make_client: ClientFactory, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    client = make_client()
    bad_phone = "514-CALL-NOW"
    long_phone = PHONE + " ext. " + "1" * 30
    long_address = ADDRESS + " " + "x" * 300

    phone = client.post("/api/auth/signup", json=signup_payload(EMAIL, phone_number=bad_phone))
    too_long = [
        client.post("/api/auth/signup", json=signup_payload(EMAIL, phone_number=long_phone)),
        client.post("/api/auth/signup", json=signup_payload(EMAIL, address=long_address)),
    ]

    assert phone.status_code == 400
    assert [response.status_code for response in too_long] == [422, 422]
    assert bad_phone not in phone.text + caplog.text
    assert_private(caplog.text, *(response.text for response in too_long))
    assert "Saint-Laurent" not in caplog.text + "".join(r.text for r in too_long)
