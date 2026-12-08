# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Connecting a restaurant to Toast: checking the credentials with Toast, then saving them
through credential_service; and reading or removing that connection."""

import logging
from collections.abc import Callable
from typing import Any
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.integrations.pos.models import PosLocation
from app.integrations.pos.toast.client import (
    ToastApiError,
    ToastAuthenticationError,
    ToastCredentials,
    ToastRateLimitError,
)
from app.integrations.pos.toast.token_store import MemoryTokenStore, ToastTokenStore
from app.modules.pos import credential_service, repository
from app.modules.pos.credential_service import TOAST

logger = logging.getLogger(__name__)

# Lists the Toast restaurants some credentials can access (see integrations/pos/toast),
# handing the token from its login to the store.
ToastLocationFinder = Callable[[ToastCredentials, ToastTokenStore], list[PosLocation]]


class ToastConnectError(Exception):
    """Toast could not be connected; nothing was saved."""


class ToastLoginRejectedError(ToastConnectError):
    """Toast rejected the client ID or secret."""


class ToastBusyError(ToastConnectError):
    """Toast is limiting logins right now."""


class ToastUnavailableError(ToastConnectError):
    """Toast could not be reached or answered with an error."""


class NoToastRestaurantError(ToastConnectError):
    """The credentials work but cannot access any restaurant."""


class MultipleToastRestaurantsError(ToastConnectError):
    """The credentials can access several restaurants; picking one is planned in #161."""


def get_toast_connection(db: Session, restaurant_id: UUID) -> dict[str, Any] | None:
    """The restaurant's Toast location ID and name, or None when it is not connected."""
    try:
        return repository.get_connection_details(db, restaurant_id, TOAST)
    except SQLAlchemyError as exc:
        raise credential_service.storage_error(db, exc) from exc


def connect_toast(
    db: Session,
    *,
    restaurant_id: UUID,
    client_id: str,
    client_secret: str,
    find_locations: ToastLocationFinder,
) -> PosLocation:
    """Check the credentials with Toast, then save them as the restaurant's Toast connection,
    with the Toast restaurant they can access.

    Nothing is saved unless Toast accepts the credentials and they can access exactly one
    restaurant. The token from that login is saved with them, so the next import or menu
    request needs no login of its own. Other restaurants' connections are never touched.
    """
    login = MemoryTokenStore()
    location = _find_one_toast_location(
        find_locations,
        ToastCredentials(client_id=client_id, client_secret=client_secret),
        login,
        restaurant_id,
    )
    replaced = credential_service.save_connection(
        db,
        restaurant_id=restaurant_id,
        provider=TOAST,
        location=location,
        client_id=client_id,
        client_secret=client_secret,
        token=login.token,
    )
    logger.info(
        "Toast reconnected, replacing the previous login (restaurant_id=%s, location_id=%s)"
        if replaced
        else "Toast connected (restaurant_id=%s, location_id=%s)",
        restaurant_id,
        location.location_id,
    )
    return location


def disconnect_toast(db: Session, *, restaurant_id: UUID) -> None:
    """Remove the restaurant's Toast connection, its login and saved token included."""
    try:
        deleted = repository.delete_connection(db, restaurant_id=restaurant_id, provider=TOAST)
        db.commit()
    except SQLAlchemyError as exc:
        raise credential_service.storage_error(db, exc) from exc
    if deleted:
        logger.info("Toast disconnected (restaurant_id=%s)", restaurant_id)
    else:
        logger.info("Toast disconnect: Toast was not connected (restaurant_id=%s)", restaurant_id)


def _find_one_toast_location(
    find_locations: ToastLocationFinder,
    credentials: ToastCredentials,
    token_store: ToastTokenStore,
    restaurant_id: UUID,
) -> PosLocation:
    """The one Toast restaurant the credentials can access, or the ToastConnectError saying why
    not. Each failure is logged with the restaurant only: never the credentials, and never
    Toast's error message, which can quote its response."""
    try:
        locations = find_locations(credentials, token_store)
    except ToastAuthenticationError as exc:
        logger.warning("Toast connect failed: login rejected (restaurant_id=%s)", restaurant_id)
        raise ToastLoginRejectedError from exc
    except ToastRateLimitError as exc:
        logger.warning(
            "Toast connect failed: Toast is limiting logins (restaurant_id=%s)", restaurant_id
        )
        raise ToastBusyError from exc
    except ToastApiError as exc:
        logger.warning(
            "Toast connect failed: Toast unavailable (restaurant_id=%s, status_code=%s)",
            restaurant_id,
            exc.status_code,
        )
        raise ToastUnavailableError from exc
    if len(locations) != 1:
        logger.warning(
            "Toast connect failed: the credentials access %d restaurants (restaurant_id=%s)",
            len(locations),
            restaurant_id,
        )
        raise MultipleToastRestaurantsError if locations else NoToastRestaurantError
    return locations[0]
