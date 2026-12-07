# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""A request ID for every HTTP request, returned in the X-Request-ID header and added to logs.

The ID lives in a context variable for the length of the request, so any log line written while
handling it (in sync endpoints too, which Starlette runs with a copy of the context) carries it.
Outside a request the ID is "-".
"""

import logging
import re
import uuid
from contextvars import ContextVar
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

REQUEST_ID_HEADER = "X-Request-ID"
NO_REQUEST_ID = "-"
# An ID sent by a proxy or client is kept only when it is short and plain, so it cannot forge
# log lines (newlines) or flood them.
_SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

_request_id: ContextVar[str] = ContextVar("request_id", default=NO_REQUEST_ID)


def get_request_id() -> str:
    """The current request's ID, or "-" outside a request."""
    return _request_id.get()


def _pick_request_id(scope: Scope) -> str:
    wanted = REQUEST_ID_HEADER.lower().encode("latin-1")
    for name, value in scope.get("headers", []):
        if name == wanted:
            candidate = bytes(value).decode("latin-1")
            if _SAFE_REQUEST_ID.match(candidate):
                return candidate
            break
    return uuid.uuid4().hex


class RequestIdMiddleware:
    """Gives each HTTP request an ID: the caller's X-Request-ID if it is safe, else a new one."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = _pick_request_id(scope)
        token = _request_id.set(request_id)

        response_started = False

        async def send_with_request_id(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
                message = {**message, "headers": [*message.get("headers", []), header]}
            await send(message)

        header = (REQUEST_ID_HEADER.encode("latin-1"), request_id.encode("latin-1"))
        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception:
            # Starlette's ServerErrorMiddleware, outside this one, would answer the unhandled
            # error with a 500 that never passes through send_with_request_id. Answer it here,
            # with the header; that middleware then sees the response started, sends nothing
            # more, and re-raises so the server still logs the error.
            if not response_started:
                await _send_server_error(send, header)
            raise
        finally:
            _request_id.reset(token)


async def _send_server_error(send: Send, header: tuple[bytes, bytes]) -> None:
    """The same plain-text 500 Starlette sends for an unhandled error, plus the request ID."""
    body = b"Internal Server Error"
    await send(
        {
            "type": "http.response.start",
            "status": 500,
            "headers": [
                (b"content-type", b"text/plain; charset=utf-8"),
                (b"content-length", str(len(body)).encode("latin-1")),
                header,
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


def install_request_id_log_records() -> None:
    """Adds ``request_id`` to every log record, so formats can use %(request_id)s.

    A record factory, not a handler filter: it covers every handler, including those added
    later (pytest's log capture, uvicorn's). Safe to call more than once.
    """
    current = logging.getLogRecordFactory()
    if getattr(current, "adds_request_id", False):
        return

    def factory(*args: Any, **kwargs: Any) -> logging.LogRecord:
        record = current(*args, **kwargs)
        record.request_id = get_request_id()
        return record

    factory.adds_request_id = True  # type: ignore[attr-defined]
    logging.setLogRecordFactory(factory)
