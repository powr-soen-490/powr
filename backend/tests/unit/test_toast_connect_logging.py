# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Connecting Toast logs why it failed, naming the restaurant but never the credentials or
Toast's own error message."""

import logging
from typing import cast
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.integrations.pos.models import PosLocation
from app.integrations.pos.toast.client import (
    ToastApiError,
    ToastAuthenticationError,
    ToastCredentials,
    ToastRateLimitError,
)
from app.integrations.pos.toast.token_store import ToastTokenStore
from app.modules.pos import connection_service

CLIENT_ID = "client-id-123"
SECRET = "very-secret-value"
TOAST_MESSAGE = "Toast said something quoting its response"
LOCATION = PosLocation(location_id="guid", name="Mykonos Grill")


def finder(
    error: Exception | None = None, locations: list[PosLocation] | None = None
) -> connection_service.ToastLocationFinder:
    def find(credentials: ToastCredentials, store: ToastTokenStore) -> list[PosLocation]:
        if error is not None:
            raise error
        return locations or []

    return find


@pytest.mark.parametrize(
    ("find", "expected", "reason"),
    [
        (
            finder(ToastAuthenticationError(TOAST_MESSAGE)),
            connection_service.ToastLoginRejectedError,
            "login rejected",
        ),
        (
            finder(ToastRateLimitError(TOAST_MESSAGE)),
            connection_service.ToastBusyError,
            "limiting logins",
        ),
        (
            finder(ToastApiError(TOAST_MESSAGE, status_code=503)),
            connection_service.ToastUnavailableError,
            "status_code=503",
        ),
        (finder(locations=[]), connection_service.NoToastRestaurantError, "access 0 restaurants"),
        (
            finder(locations=[LOCATION, LOCATION]),
            connection_service.MultipleToastRestaurantsError,
            "access 2 restaurants",
        ),
    ],
)
def test_a_failed_connect_logs_why_without_the_credentials(
    caplog: pytest.LogCaptureFixture,
    find: connection_service.ToastLocationFinder,
    expected: type[connection_service.ToastConnectError],
    reason: str,
) -> None:
    restaurant_id = uuid4()
    caplog.set_level(logging.INFO, logger=connection_service.__name__)

    with pytest.raises(expected):
        connection_service.connect_toast(
            # Nothing is saved when Toast refuses, so the session is never used.
            cast(Session, None),
            restaurant_id=restaurant_id,
            client_id=CLIENT_ID,
            client_secret=SECRET,
            find_locations=find,
        )

    assert len(caplog.records) == 1
    record = caplog.records[0]
    assert record.levelno == logging.WARNING
    message = record.getMessage()
    assert reason in message
    assert str(restaurant_id) in message
    for private in (SECRET, CLIENT_ID, TOAST_MESSAGE):
        assert private not in caplog.text
