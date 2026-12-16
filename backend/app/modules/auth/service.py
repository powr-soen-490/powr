# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Sign-up, login and current-restaurant rules, independent of HTTP handling.

The router handles cookies and token encoding; this service persists login-limit state.

Phone numbers and addresses are personal data: no log line or error message here includes them.
"""

import logging
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging_config import describe_database_error
from app.core.phone_numbers import is_phone_number
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    hash_password,
    validate_password_policy,
    verify_password,
)
from app.modules.auth import repository

logger = logging.getLogger(__name__)


class AuthError(Exception):
    """Base class for sign-up, login and current-restaurant errors."""


class SignupPolicyError(AuthError):
    """The sign-up request breaks a rule (no EULA, blank name, weak password, bad phone)."""


class AccountExistsError(AuthError):
    """An account with this email already exists."""


class AuthStorageError(AuthError):
    """The account could not be saved because of a database failure."""


class InvalidCredentialsError(AuthError):
    """Unknown email or wrong password. ``user_id`` is set only for a wrong password."""

    def __init__(self, user_id: UUID | None = None) -> None:
        super().__init__()
        self.user_id = user_id


class NotAMemberError(AuthError):
    """The user is not a member of this restaurant (or it does not exist)."""


@dataclass(frozen=True)
class Account:
    """A signed-in account; the restaurant fields are None when it has no current restaurant."""

    user_id: UUID
    email: str
    restaurant_id: UUID | None = None
    role: str | None = None
    restaurant_name: str | None = None
    first_name: str | None = None
    is_platform_admin: bool = False
    session_version: int = 0


@dataclass(frozen=True)
class Membership:
    restaurant_id: UUID
    restaurant_name: str
    role: str


@dataclass(frozen=True)
class Profile:
    first_name: str | None
    last_name: str | None
    # Personal data: kept out of repr so logging a profile never prints them.
    phone_number: str | None = field(repr=False)
    address: str | None = field(repr=False)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def _required_name(value: str, label: str) -> str:
    name = value.strip()
    if not name:
        raise SignupPolicyError(f"{label} cannot be blank.")
    return name


def _optional_text(value: str | None) -> str | None:
    stripped = (value or "").strip()
    return stripped or None


def _phone_number(value: str | None) -> str | None:
    """The trimmed phone number, None when left blank, or SignupPolicyError when it is not one.

    The message never repeats the number.
    """
    phone_number = _optional_text(value)
    if phone_number is None:
        return None
    if not is_phone_number(phone_number):
        raise SignupPolicyError("Enter a valid phone number.")
    return phone_number


def _signup_profile(
    first_name: str, last_name: str, phone_number: str | None, address: str | None
) -> repository.ProfileRow:
    return repository.ProfileRow(
        first_name=_required_name(first_name, "First name"),
        last_name=_required_name(last_name, "Last name"),
        phone_number=_phone_number(phone_number),
        address=_optional_text(address),
    )


def sign_up(
    db: Session,
    *,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
    phone_number: str | None = None,
    address: str | None = None,
    eula_accepted: bool,
    eula_version: str,
) -> Account:
    """Create the user and their EULA acceptance in one transaction.

    No restaurant is created: the account starts with no restaurant and no current restaurant.
    """
    if not eula_accepted:
        raise SignupPolicyError("EULA acceptance is required to create an account.")
    profile = _signup_profile(first_name, last_name, phone_number, address)
    try:
        validate_password_policy(password)
    except ValueError as exc:
        raise SignupPolicyError(str(exc)) from exc

    normalized_email = normalize_email(email)
    password_hash = hash_password(password)
    try:
        # A taken email stops sign-up before anything else is written, including when another
        # sign-up with this email commits at the same time.
        created = repository.insert_user(db, normalized_email, password_hash, profile)
        if created is None:
            logger.warning("Sign-up rejected: account already exists")
            raise AccountExistsError
        user_id, saved_email = created
        repository.insert_eula_acceptance(db, user_id, eula_version)
        db.commit()
    except AccountExistsError:
        db.rollback()
        raise
    except SQLAlchemyError as exc:
        # Any other constraint failure lands here too. Only a summary naming the constraint is
        # logged: the full error can quote the row, phone number and address included.
        db.rollback()
        logger.error("Database error during sign-up transaction (%s)", describe_database_error(exc))
        raise AuthStorageError from exc

    logger.info("Sign-up succeeded (user_id=%s)", user_id)
    return Account(user_id=user_id, email=saved_email)


def authenticate(db: Session, *, email: str, password: str) -> Account:
    """The account for this email and password, or InvalidCredentialsError.

    The session starts in the user's oldest restaurant, or in none if they have no restaurant.
    An unknown email still checks a dummy hash, so the response time does not reveal
    which emails have accounts.
    """
    row = repository.find_login(db, normalize_email(email))
    if row is None:
        verify_password(password, DUMMY_PASSWORD_HASH)
        raise InvalidCredentialsError
    if not verify_password(password, row.password_hash):
        raise InvalidCredentialsError(row.user_id)
    return Account(
        user_id=row.user_id,
        restaurant_id=row.restaurant_id,
        email=row.email,
        role=row.role,
        first_name=row.first_name,
        is_platform_admin=row.is_platform_admin,
        session_version=row.session_version,
    )


def find_membership(db: Session, *, user_id: UUID, restaurant_id: UUID) -> Membership:
    """The user's membership in this restaurant, or NotAMemberError."""
    row = repository.find_membership(db, user_id, restaurant_id)
    if row is None:
        raise NotAMemberError
    return Membership(
        restaurant_id=row.restaurant_id, restaurant_name=row.restaurant_name, role=row.role
    )


def list_memberships(db: Session, *, user_id: UUID) -> list[Membership]:
    return [
        Membership(
            restaurant_id=row.restaurant_id, restaurant_name=row.restaurant_name, role=row.role
        )
        for row in repository.list_memberships(db, user_id)
    ]


def get_profile(db: Session, *, user_id: UUID) -> Profile:
    """The user's own details; every field is None for an account that never entered them."""
    row = repository.find_profile(db, user_id)
    if row is None:
        return Profile(first_name=None, last_name=None, phone_number=None, address=None)
    return Profile(
        first_name=row.first_name,
        last_name=row.last_name,
        phone_number=row.phone_number,
        address=row.address,
    )


def login_is_rate_limited(
    db: Session, *, client_ip: str, email: str, max_attempts: int, window_seconds: int
) -> bool:
    """Serializes attempts for this key and checks its persisted sliding-window count."""
    normalized_email = normalize_email(email)
    try:
        repository.acquire_login_attempt_lock(db, client_ip, normalized_email)
        count = repository.count_recent_failed_logins(
            db, client_ip, normalized_email, window_seconds
        )
        return count >= max_attempts
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Database error checking login rate limit")
        raise AuthStorageError from exc


def record_failed_login(db: Session, *, client_ip: str, email: str, window_seconds: int) -> int:
    """Persists a failed login within the active attempt-lock transaction."""
    try:
        repository.insert_failed_login(db, client_ip, normalize_email(email), window_seconds)
        count = repository.count_recent_failed_logins(
            db, client_ip, normalize_email(email), window_seconds
        )
        db.commit()
        return count
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Database error recording failed login")
        raise AuthStorageError from exc


def clear_failed_logins(db: Session, *, client_ip: str, email: str) -> None:
    """Clears persistent failures after a successful login."""
    try:
        repository.clear_failed_logins(db, client_ip, normalize_email(email))
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Database error clearing failed logins")
        raise AuthStorageError from exc


def purge_expired_auth_records(db: Session, *, login_window_seconds: int) -> None:
    """Deletes logged-out sessions and failed logins that no longer affect anyone."""
    try:
        repository.delete_expired_auth_records(db, login_window_seconds)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning(
            "Database error deleting expired auth records (%s)", describe_database_error(exc)
        )
        raise AuthStorageError from exc


def revoke_session(db: Session, *, token: str, max_age_seconds: int) -> None:
    """Stores a hash of the revoked bearer token until its maximum expiry."""
    try:
        repository.revoke_session(db, token, max_age_seconds)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Database error revoking session")
        raise AuthStorageError from exc
