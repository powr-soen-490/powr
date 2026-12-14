# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""The provider-independent contract for sending one email.

The rest of the app sends email through app.modules.email.service.send_email, never through a
provider directly, so switching providers means adding one sender here and changing settings.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class EmailMessage:
    """One rendered email to one recipient."""

    to: str
    subject: str
    html: str
    text: str


class EmailSendError(Exception):
    """The provider could not be reached or refused the email.

    The message never holds the API key, the recipient or the provider's response body.
    """

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None:
        """Hands the email to the provider. Raises EmailSendError when that fails."""
        ...
