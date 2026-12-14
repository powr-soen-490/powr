# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Unit tests for send_email, its templates and the Resend and fake senders."""

import json
import logging

import httpx2
import pytest
from pydantic import SecretStr

from app.core import request_id
from app.core.config import Settings
from app.integrations.email.fake import FakeEmailSender
from app.integrations.email.resend import ResendSender
from app.integrations.email.sender import EmailMessage, EmailSendError
from app.main import create_app
from app.modules.email import service
from app.modules.email.templates import EmailTemplateError, render

API_KEY = "re_test_key_that_must_never_be_logged"
RECIPIENT = "manager@example.com"
INVITE_DATA = {
    "restaurant_name": "Chez Dylan",
    "invite_url": "https://powr.example.com/invite/abc123",
    "valid_hours": 72,
}


def resend_sender(handler: httpx2.MockTransport) -> ResendSender:
    return ResendSender(
        api_key=SecretStr(API_KEY), sender="powr <no-reply@mail.example.com>", transport=handler
    )


def message() -> EmailMessage:
    return EmailMessage(to=RECIPIENT, subject="Hello", html="<p>Hi</p>", text="Hi")


# --- Templates ---------------------------------------------------------------------------


def test_invite_template_renders_subject_html_and_text() -> None:
    subject, html, text = render("invite", INVITE_DATA)

    assert subject == "You're invited to join Chez Dylan on powr"
    assert 'href="https://powr.example.com/invite/abc123"' in html
    assert "expires in 72 hours" in text
    assert "Source-File AI Declaration" not in subject + html + text


def test_html_escapes_values_but_text_keeps_them() -> None:
    subject, html, text = render("invite", {**INVITE_DATA, "restaurant_name": "<b>Bad</b>\nX"})

    assert "<b>Bad</b>" not in html
    assert "&lt;b&gt;Bad&lt;/b&gt;" in html
    assert "<b>Bad</b>" in text
    assert "\n" not in subject


def test_missing_value_is_an_error() -> None:
    with pytest.raises(EmailTemplateError, match="invite"):
        render("invite", {"restaurant_name": "Chez Dylan"})


@pytest.mark.parametrize("name", ["no_such_template", "../invite", "invite/body.html"])
def test_unknown_or_unsafe_template_is_an_error(name: str) -> None:
    with pytest.raises(EmailTemplateError):
        render(name, INVITE_DATA)


# --- send_email --------------------------------------------------------------------------


def test_send_email_hands_the_rendered_email_to_the_sender(
    email_outbox: FakeEmailSender,
) -> None:
    assert service.send_email(RECIPIENT, "invite", INVITE_DATA) is True

    [sent] = email_outbox.sent
    assert sent.to == RECIPIENT
    assert sent.subject == "You're invited to join Chez Dylan on powr"


class FailingSender:
    def __init__(self, error: Exception) -> None:
        self.error = error

    def send(self, message: EmailMessage) -> None:
        raise self.error


@pytest.mark.parametrize(
    "error", [EmailSendError("Resend refused the email (HTTP 500)", 500), RuntimeError("bug")]
)
def test_failed_send_is_logged_with_the_request_id_and_does_not_raise(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, error: Exception
) -> None:
    monkeypatch.setattr(service, "get_email_sender", lambda: FailingSender(error))
    monkeypatch.setattr(service, "get_request_id", lambda: "req-42")

    with caplog.at_level(logging.ERROR, logger=service.__name__):
        assert service.send_email(RECIPIENT, "invite", INVITE_DATA) is False

    assert "request_id=req-42" in caplog.text
    assert "'invite'" in caplog.text
    assert RECIPIENT not in caplog.text


def test_template_mistake_raises_instead_of_being_hidden() -> None:
    with pytest.raises(EmailTemplateError):
        service.send_email(RECIPIENT, "invite", {})


def test_provider_comes_from_settings(settings: Settings) -> None:
    assert isinstance(service.build_email_sender(settings), FakeEmailSender)

    resend = settings.model_copy(
        update={
            "email_provider": "resend",
            "resend_api_key": SecretStr(API_KEY),
            "email_from": "powr <no-reply@mail.example.com>",
        }
    )
    assert isinstance(service.build_email_sender(resend), ResendSender)


# --- Resend ------------------------------------------------------------------------------


def test_resend_posts_the_email_with_the_api_key() -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, json={"id": "email-id"})

    resend_sender(httpx2.MockTransport(handler)).send(message())

    [request] = requests
    assert request.method == "POST"
    assert str(request.url) == "https://api.resend.com/emails"
    assert request.headers["Authorization"] == f"Bearer {API_KEY}"
    assert json.loads(request.content) == {
        "from": "powr <no-reply@mail.example.com>",
        "to": [RECIPIENT],
        "subject": "Hello",
        "html": "<p>Hi</p>",
        "text": "Hi",
    }


@pytest.mark.parametrize("status", [401, 422, 429, 500])
def test_resend_error_reports_the_status_but_not_the_body(status: int) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(status, json={"message": f"Invalid `to`: {RECIPIENT}"})

    with pytest.raises(EmailSendError) as caught:
        resend_sender(httpx2.MockTransport(handler)).send(message())

    assert caught.value.status_code == status
    assert RECIPIENT not in str(caught.value)
    assert API_KEY not in str(caught.value)


def test_resend_network_failure_becomes_a_send_error() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectTimeout("timed out", request=request)

    with pytest.raises(EmailSendError, match="ConnectTimeout") as caught:
        resend_sender(httpx2.MockTransport(handler)).send(message())

    assert caught.value.status_code is None
    assert caught.value.__cause__ is None


def test_resend_sender_repr_hides_the_api_key() -> None:
    sender = resend_sender(httpx2.MockTransport(lambda request: httpx2.Response(200)))
    assert API_KEY not in repr(vars(sender))


# --- Request ID in logs ------------------------------------------------------------------


def test_log_records_carry_the_request_id_outside_a_request() -> None:
    request_id.install_request_id_log_records()
    record = logging.getLogger("test").makeRecord("test", logging.INFO, "f", 1, "m", (), None)
    assert record.__dict__["request_id"] == request_id.NO_REQUEST_ID


def test_resend_sender_close_closes_its_connections() -> None:
    sender = resend_sender(httpx2.MockTransport(lambda request: httpx2.Response(200)))
    sender.close()
    with pytest.raises(RuntimeError):
        sender.send(message())


@pytest.mark.parametrize(("provider", "warned"), [("fake", True), ("resend", False)])
def test_a_deployed_app_warns_when_emails_are_not_sent(
    settings: Settings, caplog: pytest.LogCaptureFixture, provider: str, warned: bool
) -> None:
    staging = settings.model_copy(
        update={
            "environment": "staging",
            "email_provider": provider,
            "resend_api_key": SecretStr(API_KEY),
            "email_from": "powr <no-reply@mail.example.com>",
        }
    )

    with caplog.at_level(logging.WARNING, logger="app.main"):
        create_app(staging)

    assert ("EMAIL_PROVIDER is fake" in caplog.text) is warned
