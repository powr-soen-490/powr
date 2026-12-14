# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Database queries for each restaurant's POS connections: the POS location it is linked to and
the login (client ID, encrypted client secret and access token) powr reaches it with.

A restaurant has at most one connection per provider. Every query is scoped to one restaurant,
and the reads leave archived restaurants out, so nothing reaches an archived restaurant's
connection or token, even outside a request. Nothing here commits.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CursorResult, Result, text
from sqlalchemy.orm import Session

from app.integrations.pos.models import PosConnection

_ACTIVE_RESTAURANT = "restaurant_id IN (SELECT id FROM restaurants WHERE archived_at IS NULL)"


def restaurant_is_active(db: Session, restaurant_id: UUID) -> bool:
    """False when the restaurant was archived or does not exist."""
    row = db.execute(
        text("SELECT 1 FROM restaurants WHERE id = :restaurant_id AND archived_at IS NULL"),
        {"restaurant_id": restaurant_id},
    ).first()
    return row is not None


def get_connection(db: Session, restaurant_id: UUID, provider: str) -> PosConnection | None:
    row = db.execute(
        text(f"""
            SELECT id, restaurant_id, provider, location_id
            FROM pos_connections
            WHERE restaurant_id = :restaurant_id AND provider = :provider
              AND {_ACTIVE_RESTAURANT}
        """),
        {"restaurant_id": restaurant_id, "provider": provider},
    ).first()
    if row is None:
        return None
    return PosConnection(
        id=UUID(str(row[0])),
        restaurant_id=UUID(str(row[1])),
        provider=row[2],
        location_id=row[3],
    )


def get_connection_details(
    db: Session, restaurant_id: UUID, provider: str
) -> dict[str, Any] | None:
    row = (
        db.execute(
            text(f"""
                SELECT location_id, location_name
                FROM pos_connections
                WHERE restaurant_id = :restaurant_id AND provider = :provider
                  AND {_ACTIVE_RESTAURANT}
            """),
            {"restaurant_id": restaurant_id, "provider": provider},
        )
        .mappings()
        .first()
    )
    return dict(row) if row is not None else None


def get_login(db: Session, restaurant_id: UUID, provider: str) -> dict[str, Any] | None:
    """The connection with its login, secrets still encrypted."""
    row = (
        db.execute(
            text(f"""
                SELECT id, restaurant_id, provider, location_id, client_id, client_secret,
                    access_token, expires_at, needs_reconnect
                FROM pos_connections
                WHERE restaurant_id = :restaurant_id AND provider = :provider
                  AND {_ACTIVE_RESTAURANT}
            """),
            {"restaurant_id": restaurant_id, "provider": provider},
        )
        .mappings()
        .first()
    )
    return dict(row) if row is not None else None


# What the browser may see of a login: never the secret, the token or its expiry.
_LOGIN_SUMMARY = "id, provider AS pos_name, client_id, needs_reconnect"


def get_login_summary(db: Session, restaurant_id: UUID, provider: str) -> dict[str, Any] | None:
    row = (
        db.execute(
            text(f"""
                SELECT {_LOGIN_SUMMARY}
                FROM pos_connections
                WHERE restaurant_id = :restaurant_id AND provider = :provider
                  AND {_ACTIVE_RESTAURANT}
            """),
            {"restaurant_id": restaurant_id, "provider": provider},
        )
        .mappings()
        .first()
    )
    return dict(row) if row is not None else None


def list_login_summaries(db: Session, restaurant_id: UUID) -> list[dict[str, Any]]:
    rows = (
        db.execute(
            text(f"""
                SELECT {_LOGIN_SUMMARY}
                FROM pos_connections
                WHERE restaurant_id = :restaurant_id AND {_ACTIVE_RESTAURANT}
                ORDER BY provider, id
            """),
            {"restaurant_id": restaurant_id},
        )
        .mappings()
        .all()
    )
    return [dict(row) for row in rows]


def save_connection(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    location_id: str,
    location_name: str,
    client_id: str,
    encrypted_client_secret: str,
    encrypted_access_token: str | None,
    expires_at: datetime | None,
) -> None:
    """Link the restaurant to a POS location with the login that checked it, replacing the
    restaurant's connection to that provider, if any.

    The old access token belonged to the old login, so it is always replaced, and the new login
    starts out working (needs_reconnect is cleared).
    """
    db.execute(
        text("""
            INSERT INTO pos_connections
                (restaurant_id, provider, location_id, location_name, client_id, client_secret,
                 access_token, expires_at)
            VALUES (:restaurant_id, :provider, :location_id, :location_name, :client_id,
                    :client_secret, :access_token, :expires_at)
            ON CONFLICT (restaurant_id, provider) DO UPDATE
            SET location_id = EXCLUDED.location_id, location_name = EXCLUDED.location_name,
                client_id = EXCLUDED.client_id, client_secret = EXCLUDED.client_secret,
                access_token = EXCLUDED.access_token, expires_at = EXCLUDED.expires_at,
                needs_reconnect = FALSE
        """),
        {
            "restaurant_id": restaurant_id,
            "provider": provider,
            "location_id": location_id,
            "location_name": location_name,
            "client_id": client_id,
            "client_secret": encrypted_client_secret,
            "access_token": encrypted_access_token,
            "expires_at": expires_at,
        },
    )


def delete_connection(db: Session, *, restaurant_id: UUID, provider: str) -> bool:
    """Remove the restaurant's connection to the provider, login included. False when it had
    none."""
    result = db.execute(
        text("""
            DELETE FROM pos_connections
            WHERE restaurant_id = :restaurant_id AND provider = :provider
        """),
        {"restaurant_id": restaurant_id, "provider": provider},
    )
    return _changed_one_row(result)


def save_access_token(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    client_id: str,
    encrypted_access_token: str,
    expires_at: datetime | None,
) -> bool:
    """Save the token from a login with ``client_id``; False if the restaurant reconnected with
    another login or disconnected meanwhile.

    Matching on client_id keeps a login that started before a reconnect from overwriting
    the token of the newer login.
    """
    result = db.execute(
        text("""
            UPDATE pos_connections
            SET access_token = :access_token, expires_at = :expires_at
            WHERE restaurant_id = :restaurant_id AND provider = :provider
              AND client_id = :client_id
        """),
        {
            "restaurant_id": restaurant_id,
            "provider": provider,
            "client_id": client_id,
            "access_token": encrypted_access_token,
            "expires_at": expires_at,
        },
    )
    return _changed_one_row(result)


def mark_needs_reconnect(
    db: Session, *, restaurant_id: UUID, provider: str, client_id: str
) -> bool:
    """Flag that the POS rejected ``client_id``'s secret and drop its token; False if the
    restaurant reconnected with another login or disconnected meanwhile."""
    result = db.execute(
        text("""
            UPDATE pos_connections
            SET needs_reconnect = TRUE, access_token = NULL, expires_at = NULL
            WHERE restaurant_id = :restaurant_id AND provider = :provider
              AND client_id = :client_id
        """),
        {"restaurant_id": restaurant_id, "provider": provider, "client_id": client_id},
    )
    return _changed_one_row(result)


def _changed_one_row(result: Result[Any]) -> bool:
    # A plain UPDATE or DELETE always returns a CursorResult, which knows how many rows it changed.
    return isinstance(result, CursorResult) and result.rowcount == 1
