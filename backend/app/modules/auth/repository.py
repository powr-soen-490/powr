# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Database queries for sign-up, login and the session's restaurant. The service commits or
rolls back.

Archived restaurants are left out of every membership query: they can't be picked, listed or
used at login.
"""

from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import hash_session_token


@dataclass(frozen=True)
class LoginRow:
    """The account a login email belongs to, with its first restaurant membership if any."""

    user_id: UUID
    email: str
    password_hash: str = field(repr=False)
    restaurant_id: UUID | None
    role: str | None
    first_name: str | None
    is_platform_admin: bool = False
    session_version: int = 0


@dataclass(frozen=True)
class MembershipRow:
    restaurant_id: UUID
    restaurant_name: str
    role: str


@dataclass(frozen=True)
class ProfileRow:
    first_name: str | None
    last_name: str | None
    # Personal data: kept out of repr so logging a row never prints them.
    phone_number: str | None = field(repr=False)
    address: str | None = field(repr=False)


def insert_user(
    db: Session, email: str, password_hash: str, profile: ProfileRow
) -> tuple[UUID, str] | None:
    """The new user's id and email, or None when an account already has this email.

    ON CONFLICT covers only the email index (uq_users_email_lower), so two concurrent
    sign-ups with one email end with one account and one None, while every other
    constraint failure still raises IntegrityError.
    """
    row = db.execute(
        text("""
            INSERT INTO users (
                email, password_hash, first_name, last_name, phone_number, address
            )
            VALUES (
                :email, :password_hash, :first_name, :last_name, :phone_number, :address
            )
            ON CONFLICT ((lower(email))) DO NOTHING
            RETURNING id, email
        """),
        {
            "email": email,
            "password_hash": password_hash,
            "first_name": profile.first_name,
            "last_name": profile.last_name,
            "phone_number": profile.phone_number,
            "address": profile.address,
        },
    ).first()
    return (row.id, row.email) if row is not None else None


def insert_eula_acceptance(db: Session, user_id: UUID, eula_version: str) -> None:
    db.execute(
        text("""
            INSERT INTO eula_acceptances (user_id, eula_version)
            VALUES (:user_id, :eula_version)
        """),
        {"user_id": user_id, "eula_version": eula_version},
    )


def find_login(db: Session, email: str) -> LoginRow | None:
    """The account for this email, with its oldest membership; restaurant_id and role are None
    when the user belongs to no restaurant that is still active."""
    row = db.execute(
        text("""
            SELECT u.id AS user_id, u.email, u.password_hash, u.session_version, u.first_name,
                   u.is_platform_admin,
                   rm.restaurant_id, rm.role
            FROM users u
            LEFT JOIN (
                restaurant_memberships rm
                JOIN restaurants r ON r.id = rm.restaurant_id AND r.archived_at IS NULL
            ) ON rm.user_id = u.id
            WHERE LOWER(u.email) = :email
            ORDER BY rm.created_at ASC NULLS LAST
            LIMIT 1
        """),
        {"email": email},
    ).first()
    if row is None:
        return None
    return LoginRow(
        user_id=row.user_id,
        email=row.email,
        password_hash=row.password_hash,
        restaurant_id=row.restaurant_id,
        role=row.role,
        first_name=row.first_name,
        is_platform_admin=row.is_platform_admin,
        session_version=row.session_version,
    )


def find_membership(db: Session, user_id: UUID, restaurant_id: UUID) -> MembershipRow | None:
    row = db.execute(
        text("""
            SELECT r.id AS restaurant_id, r.name AS restaurant_name, rm.role
            FROM restaurant_memberships rm
            JOIN restaurants r ON r.id = rm.restaurant_id
            WHERE rm.user_id = :user_id
              AND rm.restaurant_id = :restaurant_id
              AND r.archived_at IS NULL
        """),
        {"user_id": user_id, "restaurant_id": restaurant_id},
    ).first()
    if row is None:
        return None
    return MembershipRow(
        restaurant_id=row.restaurant_id, restaurant_name=row.restaurant_name, role=row.role
    )


def list_memberships(db: Session, user_id: UUID) -> list[MembershipRow]:
    """Every active restaurant the user belongs to, oldest membership first."""
    rows = db.execute(
        text("""
            SELECT r.id AS restaurant_id, r.name AS restaurant_name, rm.role
            FROM restaurant_memberships rm
            JOIN restaurants r ON r.id = rm.restaurant_id
            WHERE rm.user_id = :user_id AND r.archived_at IS NULL
            ORDER BY rm.created_at ASC, r.name ASC
        """),
        {"user_id": user_id},
    )
    return [
        MembershipRow(
            restaurant_id=row.restaurant_id, restaurant_name=row.restaurant_name, role=row.role
        )
        for row in rows
    ]


def find_profile(db: Session, user_id: UUID) -> ProfileRow | None:
    row = db.execute(
        text("""
            SELECT first_name, last_name, phone_number, address
            FROM users
            WHERE id = :user_id
        """),
        {"user_id": user_id},
    ).first()
    if row is None:
        return None
    return ProfileRow(
        first_name=row.first_name,
        last_name=row.last_name,
        phone_number=row.phone_number,
        address=row.address,
    )


def acquire_login_attempt_lock(db: Session, client_ip: str, email: str) -> None:
    key = f"{len(client_ip)}:{client_ip}{email}"
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": key},
    )


def count_recent_failed_logins(db: Session, client_ip: str, email: str, window_seconds: int) -> int:
    count = db.execute(
        text("""
            SELECT count(*)
            FROM failed_login_attempts
            WHERE client_ip = :client_ip AND email = :email
              AND occurred_at > CURRENT_TIMESTAMP - (:window_seconds * INTERVAL '1 second')
        """),
        {"client_ip": client_ip, "email": email, "window_seconds": window_seconds},
    ).scalar_one()
    return int(count)


def _delete_expired_failed_logins(db: Session, window_seconds: int) -> None:
    db.execute(
        text("""
            DELETE FROM failed_login_attempts
            WHERE occurred_at <= CURRENT_TIMESTAMP - (:window_seconds * INTERVAL '1 second')
        """),
        {"window_seconds": window_seconds},
    )


def insert_failed_login(db: Session, client_ip: str, email: str, window_seconds: int) -> None:
    _delete_expired_failed_logins(db, window_seconds)
    db.execute(
        text("""
            INSERT INTO failed_login_attempts (client_ip, email)
            VALUES (:client_ip, :email)
        """),
        {"client_ip": client_ip, "email": email},
    )


def clear_failed_logins(db: Session, client_ip: str, email: str) -> None:
    db.execute(
        text("""
            DELETE FROM failed_login_attempts
            WHERE client_ip = :client_ip AND email = :email
        """),
        {"client_ip": client_ip, "email": email},
    )


def _delete_expired_revocations(db: Session) -> None:
    db.execute(text("DELETE FROM revoked_sessions WHERE expires_at <= CURRENT_TIMESTAMP"))


def delete_expired_auth_records(db: Session, login_window_seconds: int) -> None:
    """Deletes logged-out sessions past their expiry and failed logins outside the window."""
    _delete_expired_revocations(db)
    _delete_expired_failed_logins(db, login_window_seconds)


def revoke_session(db: Session, token: str, max_age_seconds: int) -> None:
    _delete_expired_revocations(db)
    db.execute(
        text("""
            INSERT INTO revoked_sessions (token_hash, expires_at)
            VALUES (:token_hash, CURRENT_TIMESTAMP + (:max_age * INTERVAL '1 second'))
            ON CONFLICT (token_hash) DO UPDATE SET
                expires_at = GREATEST(revoked_sessions.expires_at, EXCLUDED.expires_at)
        """),
        {
            "token_hash": hash_session_token(token),
            # The signer accepts the entire second where age == max_age.
            "max_age": max_age_seconds + 1,
        },
    )
