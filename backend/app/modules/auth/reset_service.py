# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Password recovery, independent of HTTP."""

import hashlib
import hmac
import logging
import re
import secrets

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import DEPLOYED_ENVIRONMENTS, Settings
from app.core.logging_config import describe_database_error
from app.core.security import hash_password, validate_password_policy
from app.modules.auth import reset_repository
from app.modules.auth.service import AuthError
from app.modules.email.service import send_email

logger = logging.getLogger(__name__)


class InvalidPasswordResetError(AuthError):
    """The token is unknown, expired or already consumed."""


class ResetPasswordPolicyError(AuthError):
    """The new password fails the account password policy."""


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def allow_reset_request(db: Session, email: str, ip: str, settings: Settings) -> bool:
    # The limiter also records unknown addresses, so key them with a digest rather
    # than keeping the address in a database row. Separate prefixes isolate the limits.
    email_key = hmac.digest(settings.session_secret_key.encode(), email.encode(), "sha256").hex()
    window = settings.password_reset_request_window_seconds
    with db.begin():
        allowed = reset_repository.take_attempt(
            db, f"request-ip:{ip}", settings.password_reset_request_ip_limit, window
        ) and reset_repository.take_attempt(
            db, f"request-email:{email_key}", settings.password_reset_email_limit, window
        )
        reset_repository.prune_expired(db)
    return allowed


def allow_reset_submission(db: Session, ip: str, settings: Settings) -> bool:
    with db.begin():
        allowed = reset_repository.take_attempt(
            db,
            f"submit-ip:{ip}",
            settings.password_reset_submit_ip_limit,
            settings.password_reset_submit_window_seconds,
        )
        reset_repository.prune_expired(db)
    return allowed


def issue_reset_email(
    session_factory: sessionmaker[Session], email: str, settings: Settings
) -> None:
    """Use a fresh session in the background task, and send only after commit."""
    origin = settings.frontend_base_url
    if origin is None and settings.environment in DEPLOYED_ENVIRONMENTS:
        logger.error("Password reset email requires FRONTEND_BASE_URL")
        return
    base = str(origin).rstrip("/") if origin else "http://localhost:5173"
    try:
        with session_factory.begin() as db:
            user_id = reset_repository.lock_account_by_email(db, email)
            if user_id is None:
                return
            token = secrets.token_urlsafe(32)
            reset_repository.insert_token(db, user_id, _token_digest(token))
    except SQLAlchemyError as exc:
        logger.error("Could not create password reset (%s)", describe_database_error(exc))
        return

    send_email(email, "password_reset", {"reset_url": f"{base}/reset-password#token={token}"})


def reset_password(db: Session, token: str, password: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        raise InvalidPasswordResetError
    token_hash = _token_digest(token)
    with db.begin():
        user_id = reset_repository.lock_account_for_token(db, token_hash)
        if user_id is None or not reset_repository.consume_token(db, user_id, token_hash):
            raise InvalidPasswordResetError
        try:
            validate_password_policy(password)
        except ValueError as exc:
            # Rolling back the transaction leaves the token available.
            raise ResetPasswordPolicyError(str(exc)) from exc
        reset_repository.complete_reset(db, user_id, hash_password(password))
