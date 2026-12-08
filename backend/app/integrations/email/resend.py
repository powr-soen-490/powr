# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Sends email through Resend's REST API (https://resend.com/docs/api-reference/emails)."""

import httpx2
from pydantic import SecretStr

from app.integrations.email.sender import EmailMessage, EmailSendError

RESEND_API_BASE_URL = "https://api.resend.com"
SEND_PATH = "/emails"
REQUEST_TIMEOUT_SECONDS = 10.0


class ResendSender:
    """Sends each email with one POST to Resend; it does not retry.

    One instance is shared by the whole app, so its connections are reused between emails.
    """

    def __init__(
        self,
        *,
        api_key: SecretStr,
        sender: str,
        base_url: str = RESEND_API_BASE_URL,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._sender = sender
        self._http = httpx2.Client(
            base_url=base_url, timeout=REQUEST_TIMEOUT_SECONDS, transport=transport
        )

    def close(self) -> None:
        self._http.close()

    def send(self, message: EmailMessage) -> None:
        try:
            response = self._http.post(
                SEND_PATH,
                headers={"Authorization": f"Bearer {self._api_key.get_secret_value()}"},
                json={
                    "from": self._sender,
                    "to": [message.to],
                    "subject": message.subject,
                    "html": message.html,
                    "text": message.text,
                },
            )
        except httpx2.HTTPError as exc:
            # The type only: some httpx errors quote the request, and so the recipient.
            raise EmailSendError(f"Resend could not be reached ({type(exc).__name__})") from None
        if response.is_error:
            # Not the body: Resend's error messages can quote the recipient's address.
            raise EmailSendError(
                f"Resend refused the email (HTTP {response.status_code})",
                status_code=response.status_code,
            )
