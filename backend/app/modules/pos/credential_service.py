# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Storage of each restaurant's POS login: reading, saving and encrypting it.

Each restaurant has at most one connection per provider, holding the POS location and the login
powr reaches it with. Every function takes the restaurant it acts for, and only ever reads or
changes that restaurant's connection. Client secrets and access tokens are encrypted in the
database and only decrypted for server-side calls to the POS: no function returning data for
the API includes them, and no log line here does.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.encryption import SecretEncryptionError, decrypt_secret, encrypt_secret
from app.core.logging_config import describe_database_error
from app.integrations.pos.models import PosConnection, PosLocation
from app.integrations.pos.toast.token_store import ToastToken
from app.modules.pos import repository

logger = logging.getLogger(__name__)

TOAST = "TOAST"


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


def storage_error(db: Session, exc: Exception) -> ConnectionStorageError:
    """Roll back, log a summary that quotes no row or secret, and return the error to raise."""
    db.rollback()
    if isinstance(exc, SQLAlchemyError):
        # Only a summary: the full error can quote the row, encrypted secrets included.
        logger.error(
            "Database error while handling a POS connection (%s)", describe_database_error(exc)
        )
    else:
        logger.error("A POS secret could not be encrypted or decrypted (%s)", exc)
    return ConnectionStorageError()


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
        raise storage_error(db, exc) from exc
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
        raise storage_error(db, exc) from exc


def list_login_summaries(db: Session, restaurant_id: UUID) -> list[dict[str, Any]]:
    """The restaurant's connections, as get_login_summary describes them."""
    try:
        return repository.list_login_summaries(db, restaurant_id)
    except SQLAlchemyError as exc:
        raise storage_error(db, exc) from exc


def save_connection(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    location: PosLocation,
    client_id: str,
    client_secret: str,
    token: ToastToken | None,
) -> bool:
    """Encrypt and save the login, its token and the POS location as the restaurant's
    connection to the provider, replacing any earlier one. True when it replaced one."""
    try:
        # Only for the log line; reads the location, never the saved login.
        replaced = repository.get_connection_details(db, restaurant_id, provider) is not None
        repository.save_connection(
            db,
            restaurant_id=restaurant_id,
            provider=provider,
            location_id=location.location_id,
            location_name=location.name,
            client_id=client_id,
            encrypted_client_secret=encrypt_secret(
                client_secret, context=_context(provider, "client_secret")
            ),
            encrypted_access_token=_encrypt(
                token.access_token if token else None, provider, "access_token"
            ),
            expires_at=token.expires_at if token else None,
        )
        db.commit()
    except (SQLAlchemyError, SecretEncryptionError) as exc:
        raise storage_error(db, exc) from exc
    return replaced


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
        raise storage_error(db, exc) from exc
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
        raise storage_error(db, exc) from exc
    return marked
