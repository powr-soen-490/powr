# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""PostgreSQL queries for password reset tokens and shared rate limits."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


def take_attempt(db: Session, key: str, limit: int, window_seconds: int) -> bool:
    """Reserve one attempt within the window, atomically across workers."""
    return (
        db.execute(
            text("""
            INSERT INTO password_reset_limits (key, attempts, expires_at)
            VALUES (:key, 1, statement_timestamp() + :window * INTERVAL '1 second')
            ON CONFLICT (key) DO UPDATE
            SET attempts = CASE
                    WHEN password_reset_limits.expires_at <= statement_timestamp() THEN 1
                    ELSE password_reset_limits.attempts + 1
                END,
                expires_at = CASE
                    WHEN password_reset_limits.expires_at <= statement_timestamp()
                    THEN EXCLUDED.expires_at
                    ELSE password_reset_limits.expires_at
                END
            WHERE password_reset_limits.expires_at <= statement_timestamp()
               OR password_reset_limits.attempts < :limit
            RETURNING attempts
        """),
            {"key": key, "limit": limit, "window": window_seconds},
        ).first()
        is not None
    )


def prune_expired(db: Session) -> None:
    db.execute(
        text("""
        WITH expired AS (
            SELECT key FROM password_reset_limits
            WHERE expires_at <= statement_timestamp()
            ORDER BY expires_at
            LIMIT 100 FOR UPDATE SKIP LOCKED
        )
        DELETE FROM password_reset_limits WHERE key IN (SELECT key FROM expired)
    """)
    )
    db.execute(
        text("""
        WITH expired AS (
            SELECT id FROM password_reset_tokens
            WHERE expires_at <= statement_timestamp()
            ORDER BY expires_at
            LIMIT 100 FOR UPDATE SKIP LOCKED
        )
        DELETE FROM password_reset_tokens WHERE id IN (SELECT id FROM expired)
    """)
    )


def lock_account_by_email(db: Session, email: str) -> UUID | None:
    row = db.execute(
        text("SELECT id FROM users WHERE lower(email) = :email FOR UPDATE"),
        {"email": email},
    ).first()
    return row.id if row else None


def insert_token(db: Session, user_id: UUID, token_hash: str) -> None:
    db.execute(
        text("""
            INSERT INTO password_reset_tokens (user_id, token_hash, expires_at)
            VALUES (:user_id, :token_hash, statement_timestamp() + INTERVAL '1 hour')
        """),
        {"user_id": user_id, "token_hash": token_hash},
    )


def lock_account_for_token(db: Session, token_hash: str) -> UUID | None:
    row = db.execute(
        text("""
            SELECT u.id FROM users u
            JOIN password_reset_tokens t ON t.user_id = u.id
            WHERE t.token_hash = :token_hash AND t.consumed_at IS NULL
              AND t.expires_at > statement_timestamp()
            FOR UPDATE OF u
        """),
        {"token_hash": token_hash},
    ).first()
    return row.id if row else None


def consume_token(db: Session, user_id: UUID, token_hash: str) -> bool:
    # Re-check after obtaining the account lock in case another reset won the race.
    return (
        db.execute(
            text("""
            UPDATE password_reset_tokens SET consumed_at = statement_timestamp()
            WHERE user_id = :user_id AND token_hash = :token_hash AND consumed_at IS NULL
              AND expires_at > statement_timestamp()
            RETURNING id
        """),
            {"user_id": user_id, "token_hash": token_hash},
        ).first()
        is not None
    )


def complete_reset(db: Session, user_id: UUID, password_hash: str) -> None:
    db.execute(
        text("""
            UPDATE users SET password_hash = :password_hash, session_version = session_version + 1
            WHERE id = :user_id
        """),
        {"user_id": user_id, "password_hash": password_hash},
    )
    db.execute(
        text("""
            UPDATE password_reset_tokens SET consumed_at = statement_timestamp()
            WHERE user_id = :user_id AND consumed_at IS NULL
        """),
        {"user_id": user_id},
    )
