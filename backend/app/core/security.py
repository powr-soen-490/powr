# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Password hashing (Argon2id), password policy validation, and session token helpers."""

import re
import secrets
import time
from collections import defaultdict, deque
from hashlib import sha256
from typing import Any

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from itsdangerous import BadData, URLSafeTimedSerializer
from itsdangerous.encoding import base64_decode, base64_encode

from app.core.config import get_settings

# Explicitly configure Argon2id
# NOTE: Tune `parallelism` to match the number of available CPU cores on the
# production auth server when releasing to prod.
_password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

# Pre-computed dummy hash used when a user email is not found to prevent timing enumeration.
DUMMY_PASSWORD_HASH = _password_hasher.hash("DummyTimingProtection!123")

# Sliding-window tracker of failed invite accepts (unknown, expired or used links) by client IP,
# so nobody can keep trying invite links from one address.
_failed_invite_accepts: dict[str, deque[float]] = defaultdict(deque)

SESSION_SALT = "powr-auth-session-v1"


def validate_password_policy(password: str) -> None:
    """Validates password strength requirements on the server.

    Policy:
    - 8 to 128 characters
    - At least one uppercase letter
    - At least one lowercase letter
    - At least one digit
    - At least one special character
    """
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(password) > 128:
        raise ValueError("Password must not exceed 128 characters.")
    if not re.search(r"[A-Z]", password):
        raise ValueError("Password must contain at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        raise ValueError("Password must contain at least one lowercase letter.")
    if not re.search(r"\d", password):
        raise ValueError("Password must contain at least one number.")
    if not re.search(r"[^A-Za-z0-9]", password):
        raise ValueError("Password must contain at least one special character.")


def hash_password(password: str) -> str:
    """Hashes a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verifies a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def _get_serializer(secret_key: str | None = None) -> URLSafeTimedSerializer:
    key = secret_key or get_settings().session_secret_key
    return URLSafeTimedSerializer(secret_key=key, salt=SESSION_SALT)


def create_session_token(
    user_id: str,
    restaurant_id: str | None,
    role: str | None = "owner",
    secret_key: str | None = None,
    *,
    session_version: int = 0,
) -> str:
    """Creates a cryptographically signed session token containing user and restaurant context.

    restaurant_id is None while the user has no current restaurant (e.g. right after sign-up).
    """
    payload = {
        "user_id": str(user_id),
        "restaurant_id": None if restaurant_id is None else str(restaurant_id),
        "role": role,
        "session_version": session_version,
        "jti": secrets.token_hex(16),
    }
    return _get_serializer(secret_key).dumps(payload)


def hash_session_token(token: str) -> str:
    """Hashes a bearer token before it is stored in the database."""
    return sha256(token.encode("utf-8")).hexdigest()


def verify_session_token(
    token: str,
    secret_key: str | None = None,
    max_age: int | None = None,
) -> dict[str, Any] | None:
    """Deserializes and verifies a signed session token, returning None if invalid or expired.

    Revocation is checked by get_signed_in_user, not here.
    """
    if not token:
        return None

    ttl = max_age if max_age is not None else get_settings().session_max_age_seconds
    try:
        data = _get_serializer(secret_key).loads(token, max_age=ttl)
        # Revocations hash the exact cookie. Accept only the signature encoding the signer
        # emits, so one signed session cannot have multiple hashes.
        signature = token.rsplit(".", 1)[-1]
        if base64_encode(base64_decode(signature)).decode("ascii") != signature:
            return None
        if isinstance(data, dict):
            return data
        return None
    except BadData:
        return None


def _prune_expired_attempts(attempts: deque[float], now: float, window_seconds: int) -> None:
    cutoff = now - window_seconds
    while attempts and attempts[0] <= cutoff:
        attempts.popleft()


def is_invite_accept_rate_limited(client_ip: str) -> bool:
    """Checks if this client IP has reached the failed invite-accept limit in the active window."""
    settings = get_settings()
    attempts = _failed_invite_accepts.get(client_ip)
    if not attempts:
        return False

    _prune_expired_attempts(attempts, time.monotonic(), settings.invite_accept_window_seconds)
    if not attempts:
        _failed_invite_accepts.pop(client_ip, None)
        return False

    return len(attempts) >= settings.invite_accept_max_failed_attempts


def record_failed_invite_accept(client_ip: str) -> int:
    """Records a failed invite accept and returns the active failure count."""
    now = time.monotonic()
    attempts = _failed_invite_accepts[client_ip]
    _prune_expired_attempts(attempts, now, get_settings().invite_accept_window_seconds)
    attempts.append(now)
    return len(attempts)
