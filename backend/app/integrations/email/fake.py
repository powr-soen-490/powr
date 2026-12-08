# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""A sender that records emails instead of sending them, for local development and tests."""

import logging
import threading

from app.integrations.email.sender import EmailMessage

logger = logging.getLogger(__name__)


class FakeEmailSender:
    """Keeps every email in ``sent``; nothing leaves the machine.

    Logs only the subject, so a developer sees an email "went out". The body is left out of
    the logs because it can hold one-time links (invites, password resets).
    """

    def __init__(self) -> None:
        self.sent: list[EmailMessage] = []
        self._lock = threading.Lock()

    def send(self, message: EmailMessage) -> None:
        with self._lock:
            self.sent.append(message)
        logger.info("Email recorded, not sent (EMAIL_PROVIDER=fake): %r", message.subject)
