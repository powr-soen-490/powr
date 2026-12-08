# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""POS connection rules and transactions, independent of HTTP handling.

Each restaurant has at most one connection per provider, holding the POS location and the login
powr reaches it with. Every function takes the restaurant it acts for, and only ever reads or
changes that restaurant's connection. Client secrets and access tokens are encrypted in the
database and only decrypted for server-side calls to the POS: no function returning data for
the API includes them, and no log line here does.
"""

import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, TypedDict
from uuid import UUID

import httpx2
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.encryption import SecretEncryptionError, decrypt_secret, encrypt_secret
from app.core.logging_config import describe_database_error
from app.integrations.pos.models import PosConnection, PosLocation, SaleLine
from app.integrations.pos.toast.client import (
    ToastApiError,
    ToastAuthenticationError,
    ToastCredentials,
    ToastRateLimitError,
)
from app.integrations.pos.toast.recorded import recorded_toast_transport
from app.integrations.pos.toast.token_store import MemoryTokenStore, ToastTokenStore
from app.modules.pos import repository, sales_repository
from app.modules.pos.sales_repository import DailySales

logger = logging.getLogger(__name__)

TOAST = "TOAST"


def toast_transport() -> httpx2.BaseTransport | None:
    """How requests reach Toast: None for the real API, or the recorded week when
    TOAST_USE_RECORDED_DATA is on for local development."""
    if get_settings().toast_use_recorded_data:
        return recorded_toast_transport()
    return None


# Lists the Toast restaurants some credentials can access (see integrations/pos/toast),
# handing the token from its login to the store.
ToastLocationFinder = Callable[[ToastCredentials, ToastTokenStore], list[PosLocation]]


class DailyAggregation(TypedDict):
    items: Decimal
    revenue: Decimal
    orders: set[str]


@dataclass(frozen=True)
class SalesAggregation:
    daily: dict[str, DailyAggregation]
    total_orders: int
    total_items: Decimal
    total_revenue: Decimal


def aggregate_sales(
    lines: Iterable[SaleLine], start_date: date, end_date: date
) -> SalesAggregation:
    """Summarize non-voided lines within the inclusive business-date window."""
    daily: dict[str, DailyAggregation] = {}
    for line in lines:
        if line.is_voided or not start_date <= line.business_date <= end_date:
            continue
        stat = daily.setdefault(
            str(line.business_date),
            DailyAggregation(items=Decimal("0"), revenue=Decimal("0"), orders=set()),
        )
        stat["items"] += line.quantity
        stat["revenue"] += line.price or Decimal("0")
        stat["orders"].add(line.order_id)
    order_ids: set[str] = set()
    for stat in daily.values():
        order_ids.update(stat["orders"])
    return SalesAggregation(
        daily=daily,
        total_orders=len(order_ids),
        total_items=sum((stat["items"] for stat in daily.values()), Decimal("0")),
        total_revenue=sum((stat["revenue"] for stat in daily.values()), Decimal("0")),
    )


@dataclass(frozen=True)
class SalesSummary:
    daily: list[DailySales]
    total_orders: int
    total_items: Decimal
    total_revenue: Decimal


def get_sales_summary(
    db: Session, *, restaurant_id: UUID, start_date: date, end_date: date
) -> SalesSummary:
    """Imported Toast sales per business day; empty until an import has saved some."""
    daily = sales_repository.daily_sales(
        db, restaurant_id=restaurant_id, provider=TOAST, start_date=start_date, end_date=end_date
    )
    return SalesSummary(
        daily=daily,
        # An order belongs to one business day, so adding the days counts each order once.
        total_orders=sum(day.orders for day in daily),
        total_items=sum((day.items for day in daily), Decimal("0")),
        total_revenue=sum((day.revenue for day in daily), Decimal("0")),
    )


class ConnectionStorageError(Exception):
    """The POS connection could not be read or saved: the database failed, or a secret could
    not be encrypted or decrypted with the configured key."""


@dataclass(frozen=True)
class SavedLogin:
    """A restaurant's POS connection and its decrypted login, for server-side calls to the POS
    only. repr leaves the secret and the token out, so logging one never prints them."""

    connection: PosConnection
    client_id: str
    client_secret: str = field(repr=False)
    access_token: str | None = field(repr=False)
    # When the access token stops working (UTC), or None when the POS did not say.
    expires_at: datetime | None
    # True when the POS rejected the client ID or secret; reconnecting clears it.
    needs_reconnect: bool


def _context(provider: str, secret: str) -> str:
    # Binds each encrypted value to its provider and field, so one can't be swapped for another.
    # The prefix is the table these secrets were first saved in; 15_pos_connection_credentials.sql
    # moved them without re-encrypting, so changing it would make every saved secret unreadable.
    return f"pos_credentials:{provider}:{secret}"


def _encrypt(value: str | None, provider: str, secret: str) -> str | None:
    if value is None:
        return None
    return encrypt_secret(value, context=_context(provider, secret))


def _decrypt(value: str | None, provider: str, secret: str) -> str | None:
    if value is None:
        return None
    return decrypt_secret(value, context=_context(provider, secret))


def _storage_error(db: Session, exc: Exception) -> ConnectionStorageError:
    db.rollback()
    if isinstance(exc, SQLAlchemyError):
        # Only a summary: the full error can quote the row, encrypted secrets included.
        logger.error(
            "Database error while handling a POS connection (%s)", describe_database_error(exc)
        )
    else:
        logger.error("A POS secret could not be encrypted or decrypted (%s)", exc)
    return ConnectionStorageError()


def get_toast_connection(db: Session, restaurant_id: UUID) -> dict[str, Any] | None:
    """The restaurant's Toast location ID and name, or None when it is not connected."""
    try:
        return repository.get_connection_details(db, restaurant_id, TOAST)
    except SQLAlchemyError as exc:
        raise _storage_error(db, exc) from exc


def get_saved_login(db: Session, restaurant_id: UUID, provider: str) -> SavedLogin | None:
    """The restaurant's connection to the provider with its decrypted login, or None when it is
    not connected or was archived."""
    try:
        row = repository.get_login(db, restaurant_id, provider)
        if row is None:
            return None
        client_secret = decrypt_secret(
            row["client_secret"], context=_context(provider, "client_secret")
        )
        access_token = _decrypt(row["access_token"], provider, "access_token")
    except (SQLAlchemyError, SecretEncryptionError) as exc:
        raise _storage_error(db, exc) from exc
    return SavedLogin(
        connection=PosConnection(
            id=row["id"],
            restaurant_id=row["restaurant_id"],
            provider=row["provider"],
            location_id=row["location_id"],
        ),
        client_id=row["client_id"],
        client_secret=client_secret,
        access_token=access_token,
        expires_at=row["expires_at"],
        needs_reconnect=row["needs_reconnect"],
    )


def get_login_summary(db: Session, restaurant_id: UUID, provider: str) -> dict[str, Any] | None:
    """What the browser may see of the restaurant's login to the provider (id, pos_name,
    client_id, needs_reconnect), or None when it is not connected. Nothing is decrypted."""
    try:
        return repository.get_login_summary(db, restaurant_id, provider)
    except SQLAlchemyError as exc:
        raise _storage_error(db, exc) from exc


def list_login_summaries(db: Session, restaurant_id: UUID) -> list[dict[str, Any]]:
    """The restaurant's connections, as get_login_summary describes them."""
    try:
        return repository.list_login_summaries(db, restaurant_id)
    except SQLAlchemyError as exc:
        raise _storage_error(db, exc) from exc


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
        find_locations, ToastCredentials(client_id=client_id, client_secret=client_secret), login
    )
    token = login.token
    try:
        repository.save_connection(
            db,
            restaurant_id=restaurant_id,
            provider=TOAST,
            location_id=location.location_id,
            location_name=location.name,
            client_id=client_id,
            encrypted_client_secret=encrypt_secret(
                client_secret, context=_context(TOAST, "client_secret")
            ),
            encrypted_access_token=_encrypt(
                token.access_token if token else None, TOAST, "access_token"
            ),
            expires_at=token.expires_at if token else None,
        )
        db.commit()
    except (SQLAlchemyError, SecretEncryptionError) as exc:
        raise _storage_error(db, exc) from exc
    return location


def disconnect_toast(db: Session, *, restaurant_id: UUID) -> None:
    """Remove the restaurant's Toast connection, its login and saved token included."""
    try:
        repository.delete_connection(db, restaurant_id=restaurant_id, provider=TOAST)
        db.commit()
    except SQLAlchemyError as exc:
        raise _storage_error(db, exc) from exc


def _find_one_toast_location(
    find_locations: ToastLocationFinder,
    credentials: ToastCredentials,
    token_store: ToastTokenStore,
) -> PosLocation:
    try:
        locations = find_locations(credentials, token_store)
    except ToastAuthenticationError as exc:
        raise ToastLoginRejectedError from exc
    except ToastRateLimitError as exc:
        raise ToastBusyError from exc
    except ToastApiError as exc:
        raise ToastUnavailableError from exc
    if not locations:
        raise NoToastRestaurantError
    if len(locations) > 1:
        raise MultipleToastRestaurantsError
    return locations[0]


def save_access_token(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    client_id: str,
    access_token: str,
    expires_at: datetime | None,
) -> bool:
    """Encrypt and save the token from a login with ``client_id`` on the restaurant's
    connection, so its later requests reuse it.

    ``expires_at`` is when the token stops working (UTC-aware), or None when the provider did
    not say. Returns False, saving nothing, when the restaurant reconnected with another login
    or disconnected in the meantime.
    """
    if expires_at is not None and expires_at.tzinfo is None:
        raise ValueError("expires_at must be timezone-aware.")
    try:
        saved = repository.save_access_token(
            db,
            restaurant_id=restaurant_id,
            provider=provider,
            client_id=client_id,
            encrypted_access_token=encrypt_secret(
                access_token, context=_context(provider, "access_token")
            ),
            expires_at=expires_at,
        )
        db.commit()
    except (SQLAlchemyError, SecretEncryptionError) as exc:
        raise _storage_error(db, exc) from exc
    return saved


def mark_needs_reconnect(
    db: Session, *, restaurant_id: UUID, provider: str, client_id: str
) -> bool:
    """Record that the provider rejected ``client_id``'s secret, so the owner must reconnect.

    Only for rejected credentials: an expired token or a busy provider never calls this.
    Returns False, changing nothing, when the restaurant reconnected with another login or
    disconnected.
    """
    try:
        marked = repository.mark_needs_reconnect(
            db, restaurant_id=restaurant_id, provider=provider, client_id=client_id
        )
        db.commit()
    except SQLAlchemyError as exc:
        raise _storage_error(db, exc) from exc
    return marked
