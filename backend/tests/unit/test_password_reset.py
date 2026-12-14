# Source-File AI Declaration
# AI contribution: 50% or more AI-generated

from unittest.mock import Mock

import pytest
from fastapi import BackgroundTasks, HTTPException, Request, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api import password_reset
from app.core.config import Settings
from app.integrations.email.fake import FakeEmailSender
from app.modules.auth import reset_service
from app.schemas.auth import ForgotPasswordRequest, ResetPasswordRequest


def test_reset_endpoints_hide_storage_errors(
    settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    db = Mock(spec=Session)
    db.begin.side_effect = SQLAlchemyError("private database details")
    request = Request({"type": "http", "client": ("192.0.2.1", 1234)})

    with pytest.raises(HTTPException) as forgot_error:
        password_reset.forgot_password(
            ForgotPasswordRequest(email="chef@example.com"),
            request,
            BackgroundTasks(),
            db,
            settings,
        )
    with pytest.raises(HTTPException) as reset_error:
        password_reset.reset_password(
            ResetPasswordRequest(token="a" * 43, password="New!Password123"),
            request,
            Response(),
            db,
            settings,
        )

    for error in (forgot_error.value, reset_error.value):
        assert error.status_code == 503
        assert error.detail == "Please try again later."
    assert "Password reset database error" in caplog.text
    assert "private database details" not in caplog.text


def test_malformed_token_is_rejected_before_opening_a_transaction() -> None:
    db = Mock(spec=Session)

    with pytest.raises(reset_service.InvalidPasswordResetError):
        reset_service.reset_password(db, "malformed", "New!Password123")

    db.begin.assert_not_called()


def test_reset_email_is_skipped_if_its_token_cannot_be_stored(
    settings: Settings, email_outbox: FakeEmailSender, caplog: pytest.LogCaptureFixture
) -> None:
    session_factory = Mock()
    session_factory.begin.side_effect = SQLAlchemyError("private database details")

    reset_service.issue_reset_email(session_factory, "chef@example.com", settings)

    assert not email_outbox.sent
    assert "Could not create password reset" in caplog.text
    assert "private database details" not in caplog.text
