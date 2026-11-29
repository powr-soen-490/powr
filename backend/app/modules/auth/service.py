# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Sign-up and login rules, independent of HTTP handling.

Rate limiting, cookies and session tokens stay in the router: they depend on the request.
"""

import logging
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.security import (
    DUMMY_PASSWORD_HASH,
    hash_password,
    validate_password_policy,
    verify_password,
)
from app.modules.auth import repository

logger = logging.getLogger(__name__)

OWNER = "owner"


class AuthError(Exception):
    """Base class for sign-up and login errors."""


class SignupPolicyError(AuthError):
    """The sign-up request breaks a rule (no EULA, blank restaurant name, weak password)."""


class AccountExistsError(AuthError):
    """An account with this email already exists."""


class AuthStorageError(AuthError):
    """The account could not be saved because of a database failure."""


class InvalidCredentialsError(AuthError):
    """Unknown email or wrong password. ``user_id`` is set only for a wrong password."""

    def __init__(self, user_id: UUID | None = None) -> None:
        super().__init__()
        self.user_id = user_id


@dataclass(frozen=True)
class Account:
    user_id: UUID
    restaurant_id: UUID
    email: str
    role: str
    restaurant_name: str | None = None


def normalize_email(email: str) -> str:
    return email.strip().lower()


def sign_up_owner(
    db: Session,
    *,
    restaurant_name: str,
    email: str,
    password: str,
    eula_accepted: bool,
    eula_version: str,
) -> Account:
    """Create the restaurant, its owner account and the EULA acceptance in one transaction."""
    if not eula_accepted:
        raise SignupPolicyError("EULA acceptance is required to create an account.")
    name = restaurant_name.strip()
    if not name:
        raise SignupPolicyError("Restaurant name cannot be blank.")
    try:
        validate_password_policy(password)
    except ValueError as exc:
        raise SignupPolicyError(str(exc)) from exc

    normalized_email = normalize_email(email)
    password_hash = hash_password(password)
    try:
        existing_user_id = repository.find_user_id(db, normalized_email)
        if existing_user_id is not None:
            logger.warning(
                "Sign-up rejected: account already exists (user_id=%s)", existing_user_id
            )
            raise AccountExistsError
        restaurant_id, saved_name = repository.insert_restaurant(db, name)
        user_id, saved_email = repository.insert_user(db, normalized_email, password_hash)
        repository.insert_membership(db, restaurant_id, user_id, OWNER)
        repository.insert_eula_acceptance(db, user_id, eula_version)
        db.commit()
    except AccountExistsError:
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        logger.warning("Sign-up failed due to database integrity constraint")
        raise AccountExistsError from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Database error during sign-up transaction")
        raise AuthStorageError from exc

    logger.info(
        "Sign-up succeeded (user_id=%s, restaurant_id=%s, role=%s)",
        user_id,
        restaurant_id,
        OWNER,
    )
    return Account(
        user_id=user_id,
        restaurant_id=restaurant_id,
        email=saved_email,
        role=OWNER,
        restaurant_name=saved_name,
    )


def authenticate(db: Session, *, email: str, password: str) -> Account:
    """The account for this email and password, or InvalidCredentialsError.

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
        user_id=row.user_id, restaurant_id=row.restaurant_id, email=row.email, role=row.role
    )
