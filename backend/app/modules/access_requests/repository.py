# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Database queries for access requests (issue #220).

Powr admins can list requests globally; restaurant owners only list requests for their current
restaurant. Emails are compared in lower case, as they are stored.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

OPEN_STATUSES = ("pending", "waitlist")

# Each request with the names and dates the admin Access requests and owner Team pages show.
_SELECT = """
    SELECT ar.id, ar.role, ar.email, ar.status, ar.restaurant_id,
           COALESCE(r.name, ar.restaurant_name) AS restaurant_name,
           ar.requester_name, ar.city, ar.pos, ar.website, ar.note,
           requester.email AS requested_by_email, decider.email AS decided_by_email,
           ar.decided_at, ar.created_at, ar.invite_id,
           i.expires_at AS invite_expires_at, i.accepted_at AS invite_accepted_at
    FROM access_requests ar
    LEFT JOIN restaurants r ON r.id = ar.restaurant_id
    LEFT JOIN users requester ON requester.id = ar.requested_by
    LEFT JOIN users decider ON decider.id = ar.decided_by
    LEFT JOIN invites i ON i.id = ar.invite_id
"""


def account_exists(db: Session, email: str) -> bool:
    row = db.execute(
        text("SELECT 1 FROM users WHERE LOWER(email) = :email"), {"email": email}
    ).first()
    return row is not None


def user_email(db: Session, user_id: UUID) -> str | None:
    row = db.execute(text("SELECT email FROM users WHERE id = :user_id"), {"user_id": user_id})
    return row.scalar_one_or_none()


def find_owner_request(db: Session, email: str) -> dict[str, Any] | None:
    """The newest owner request for this email that is still waiting or approved, locked."""
    row = db.execute(
        text("""
            SELECT id, status FROM access_requests
            WHERE role = 'owner' AND LOWER(email) = :email
              AND status IN ('pending', 'waitlist', 'approved')
            ORDER BY created_at DESC
            LIMIT 1
            FOR UPDATE
        """),
        {"email": email},
    ).first()
    return None if row is None else dict(row._mapping)


def find_pending_manager_request(db: Session, *, restaurant_id: UUID, email: str) -> UUID | None:
    row = db.execute(
        text("""
            SELECT id FROM access_requests
            WHERE role = 'kitchen_manager'
              AND restaurant_id = :restaurant_id
              AND LOWER(email) = :email
              AND status = 'pending'
            ORDER BY created_at DESC
            LIMIT 1
            FOR UPDATE
        """),
        {"restaurant_id": restaurant_id, "email": email},
    ).first()
    return None if row is None else row.id


def insert_request(
    db: Session,
    *,
    role: str,
    email: str,
    restaurant_id: UUID | None,
    status: str,
    requested_by: UUID | None,
    decided_by: UUID | None = None,
) -> UUID:
    """A new request; when decided_by is given, it is decided now."""
    row = db.execute(
        text("""
            INSERT INTO access_requests
                (role, email, restaurant_id, status, requested_by, decided_by, decided_at)
            VALUES (
                :role, :email, :restaurant_id, :status, :requested_by, :decided_by,
                CASE WHEN CAST(:decided_by AS UUID) IS NULL THEN NULL ELSE NOW() END
            )
            RETURNING id
        """),
        {
            "role": role,
            "email": email,
            "restaurant_id": restaurant_id,
            "status": status,
            "requested_by": requested_by,
            "decided_by": decided_by,
        },
    ).one()
    request_id: UUID = row.id
    return request_id


def insert_owner_request(
    db: Session,
    *,
    email: str,
    status: str,
    requester_name: str,
    restaurant_name: str,
    city: str,
    pos: str,
    website: str | None,
    note: str | None,
) -> UUID | None:
    """An owner's own request from the landing page. None when one for this email is already
    waiting: uq_access_requests_open allows one, even when two arrive at the same time."""
    row = db.execute(
        text("""
            INSERT INTO access_requests
                (role, email, status, requester_name, restaurant_name, city, pos, website, note)
            VALUES (
                'owner', :email, :status, :requester_name, :restaurant_name, :city, :pos,
                :website, :note
            )
            ON CONFLICT DO NOTHING
            RETURNING id
        """),
        {
            "email": email,
            "status": status,
            "requester_name": requester_name,
            "restaurant_name": restaurant_name,
            "city": city,
            "pos": pos,
            "website": website,
            "note": note,
        },
    ).first()
    return None if row is None else row.id


def take_attempt(db: Session, key: str, limit: int, window_seconds: int) -> bool:
    """Counts one attempt for this key and says whether it is within the limit. Atomic, so two
    requests at the same time on two server processes cannot both take the last attempt. The
    count starts again once the window is over."""
    row = db.execute(
        text("""
            INSERT INTO access_request_limits (key, attempts, expires_at)
            VALUES (:key, 1, statement_timestamp() + :window * INTERVAL '1 second')
            ON CONFLICT (key) DO UPDATE
            SET attempts = CASE
                    WHEN access_request_limits.expires_at <= statement_timestamp() THEN 1
                    ELSE access_request_limits.attempts + 1
                END,
                expires_at = CASE
                    WHEN access_request_limits.expires_at <= statement_timestamp()
                    THEN EXCLUDED.expires_at
                    ELSE access_request_limits.expires_at
                END
            WHERE access_request_limits.expires_at <= statement_timestamp()
               OR access_request_limits.attempts < :limit
            RETURNING attempts
        """),
        {"key": key, "limit": limit, "window": window_seconds},
    ).first()
    return row is not None


def prune_expired_limits(db: Session) -> None:
    """Deletes up to 100 finished windows, skipping any another request is using."""
    db.execute(
        text("""
            WITH expired AS (
                SELECT key FROM access_request_limits
                WHERE expires_at <= statement_timestamp()
                ORDER BY expires_at
                LIMIT 100 FOR UPDATE SKIP LOCKED
            )
            DELETE FROM access_request_limits WHERE key IN (SELECT key FROM expired)
        """)
    )


def lock_request(db: Session, request_id: UUID) -> dict[str, Any] | None:
    """The request, locked until the transaction ends, so two admins deciding it at the same
    time go one after the other."""
    row = db.execute(
        text("""
            SELECT ar.id, ar.role, ar.email, ar.status, ar.restaurant_id, ar.requested_by,
                   ar.invite_id, i.accepted_at AS invite_accepted_at
            FROM access_requests ar
            LEFT JOIN invites i ON i.id = ar.invite_id
            WHERE ar.id = :request_id
            FOR UPDATE OF ar
        """),
        {"request_id": request_id},
    ).first()
    return None if row is None else dict(row._mapping)


def decide(db: Session, request_id: UUID, *, status: str, decided_by: UUID) -> None:
    db.execute(
        text("""
            UPDATE access_requests
            SET status = :status, decided_by = :decided_by, decided_at = NOW()
            WHERE id = :request_id
        """),
        {"request_id": request_id, "status": status, "decided_by": decided_by},
    )


def set_invite(db: Session, request_id: UUID, invite_id: UUID) -> None:
    db.execute(
        text("UPDATE access_requests SET invite_id = :invite_id WHERE id = :request_id"),
        {"request_id": request_id, "invite_id": invite_id},
    )


def get_request(db: Session, request_id: UUID) -> dict[str, Any] | None:
    row = db.execute(text(_SELECT + " WHERE ar.id = :request_id"), {"request_id": request_id})
    found = row.first()
    return None if found is None else dict(found._mapping)


def list_requests(db: Session, status: str | None) -> list[dict[str, Any]]:
    """Every request, or those with this status; waiting ones oldest first (the first to
    answer), decided ones newest first."""
    rows = db.execute(
        text(
            _SELECT
            + """
            WHERE CAST(:status AS TEXT) IS NULL OR ar.status = :status
            ORDER BY (ar.status IN ('pending', 'waitlist')) DESC,
                     CASE WHEN ar.status IN ('pending', 'waitlist') THEN ar.created_at END ASC,
                     COALESCE(ar.decided_at, ar.created_at) DESC
            """
        ),
        {"status": status},
    ).all()
    return [dict(row._mapping) for row in rows]


def list_restaurant_requests(db: Session, restaurant_id: UUID) -> list[dict[str, Any]]:
    rows = db.execute(
        text(
            _SELECT
            + """
            WHERE ar.restaurant_id = :restaurant_id AND ar.role = 'kitchen_manager'
            ORDER BY ar.created_at DESC
            """
        ),
        {"restaurant_id": restaurant_id},
    ).all()
    return [dict(row._mapping) for row in rows]
