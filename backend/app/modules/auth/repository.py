# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Database queries for sign-up and login. The service commits or rolls back."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import hash_session_token


@dataclass(frozen=True)
class LoginRow:
    """The account a login email belongs to, with its first restaurant membership."""

    user_id: UUID
    email: str
    password_hash: str
    restaurant_id: UUID
    role: str


def insert_restaurant(db: Session, name: str) -> tuple[UUID, str]:
    row = db.execute(
        text("INSERT INTO restaurants (name) VALUES (:name) RETURNING id, name"),
        {"name": name},
    ).one()
    return row.id, row.name


def insert_user(db: Session, email: str, password_hash: str) -> tuple[UUID, str] | None:
    """The new user's id and email, or None when an account already has this email.

    ON CONFLICT covers only the email index (uq_users_email_lower), so two concurrent
    sign-ups with one email end with one account and one None, while every other
    constraint failure still raises IntegrityError.
    """
    row = db.execute(
        text("""
            INSERT INTO users (email, password_hash)
            VALUES (:email, :password_hash)
            ON CONFLICT ((lower(email))) DO NOTHING
            RETURNING id, email
        """),
        {"email": email, "password_hash": password_hash},
    ).first()
    return (row.id, row.email) if row is not None else None


def insert_membership(db: Session, restaurant_id: UUID, user_id: UUID, role: str) -> None:
    db.execute(
        text("""
            INSERT INTO restaurant_memberships (restaurant_id, user_id, role)
            VALUES (:restaurant_id, :user_id, :role)
        """),
        {"restaurant_id": restaurant_id, "user_id": user_id, "role": role},
    )


def insert_eula_acceptance(db: Session, user_id: UUID, eula_version: str) -> None:
    db.execute(
        text("""
            INSERT INTO eula_acceptances (user_id, eula_version)
            VALUES (:user_id, :eula_version)
        """),
        {"user_id": user_id, "eula_version": eula_version},
    )


def find_login(db: Session, email: str) -> LoginRow | None:
    row = db.execute(
        text("""
            SELECT u.id AS user_id, u.email, u.password_hash, rm.restaurant_id, rm.role
            FROM users u
            JOIN restaurant_memberships rm ON rm.user_id = u.id
            WHERE LOWER(u.email) = :email
            ORDER BY rm.created_at ASC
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


def insert_failed_login(db: Session, client_ip: str, email: str, window_seconds: int) -> None:
    db.execute(
        text("""
            DELETE FROM failed_login_attempts
            WHERE occurred_at <= CURRENT_TIMESTAMP - (:window_seconds * INTERVAL '1 second')
        """),
        {"window_seconds": window_seconds},
    )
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


def revoke_session(db: Session, token: str, max_age_seconds: int) -> None:
    db.execute(text("DELETE FROM revoked_sessions WHERE expires_at <= CURRENT_TIMESTAMP"))
    db.execute(
        text("""
            INSERT INTO revoked_sessions (token_hash, expires_at)
            VALUES (:token_hash, CURRENT_TIMESTAMP + (:max_age * INTERVAL '1 second'))
            ON CONFLICT (token_hash) DO UPDATE SET
                expires_at = GREATEST(revoked_sessions.expires_at, EXCLUDED.expires_at)
        """),
        {
            "token_hash": hash_session_token(token),
            "max_age": max_age_seconds,
        },
    )
