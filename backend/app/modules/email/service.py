# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""send_email: the one way the app sends email. No HTTP handling here.

Call it after the database work is committed. A failed send is logged and reported as False;
it never raises, so the action that triggered the email (an invite, a password reset) still
succeeds. A template mistake does raise (EmailTemplateError): it is a bug, which tests catch.
"""

import logging
from collections.abc import Mapping
from functools import lru_cache
from typing import Any

from app.core.config import Settings, get_settings
from app.core.request_id import get_request_id
from app.integrations.email.fake import FakeEmailSender
from app.integrations.email.resend import ResendSender
from app.integrations.email.sender import EmailMessage, EmailSender, EmailSendError
from app.modules.email.templates import render

logger = logging.getLogger(__name__)


@lru_cache
def get_email_sender() -> EmailSender:
    """The sender chosen by EMAIL_PROVIDER, built once and shared."""
    return build_email_sender(get_settings())


def build_email_sender(settings: Settings) -> EmailSender:
    if settings.email_provider == "resend":
        # Settings refuse to load with Resend selected but no key or sender.
        assert settings.resend_api_key is not None
        assert settings.email_from is not None
        return ResendSender(api_key=settings.resend_api_key, sender=settings.email_from)
    return FakeEmailSender()


def send_email(to: str, template: str, data: Mapping[str, Any]) -> bool:
    """Renders ``template`` with ``data`` and sends it to ``to``. True when it was sent.

    Logs never hold the recipient's address or the email's content.
    """
    subject, html, text = render(template, data)
    message = EmailMessage(to=to, subject=subject, html=html, text=text)
    try:
        get_email_sender().send(message)
    except EmailSendError as exc:
        logger.error(
            "Email %r was not sent (request_id=%s, status=%s): %s",
            template,
            get_request_id(),
            exc.status_code,
            exc,
        )
        return False
    except Exception:
        # A bug in a sender must not fail the request either. The traceback is kept to debug
        # it; senders turn everything about the provider's answer into EmailSendError.
        logger.exception("Email %r was not sent (request_id=%s)", template, get_request_id())
        return False
    return True
