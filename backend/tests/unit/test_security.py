# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Unit tests for security helpers: password policy, tokens and proxy-derived client addresses."""

import time

import pytest
from argon2 import Type, extract_parameters
from itsdangerous import TimestampSigner
from pydantic import ValidationError
from starlette.requests import Request

from app.core.auth import get_client_ip
from app.core.config import Settings
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_session_token,
    hash_password,
    hash_session_token,
    validate_password_policy,
    verify_password,
    verify_session_token,
)

VALID_PASSWORD = "Str0ng!Password"
SECRET = "unit-test-secret"
OTHER_SECRET = "another-secret"
USER_ID = "8f6c1a52-0d1e-4c3f-9a57-2b7f3c1e9d10"
RESTAURANT_ID = "1b2d3c4e-5f60-4718-8a9b-0c1d2e3f4a5b"

# OWASP minimums for Argon2id: 19 MiB of memory and 2 iterations.
OWASP_MIN_MEMORY_KIB = 19 * 1024
OWASP_MIN_TIME_COST = 2


# --- Password policy -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "password",
    [VALID_PASSWORD, "Aa1!aaaa", "Aa1!" + "a" * 124],
    ids=["typical", "shortest-allowed-8", "longest-allowed-128"],
)
def test_policy_accepts_passwords_that_meet_every_rule(password: str) -> None:
    validate_password_policy(password)


@pytest.mark.parametrize(
    ("password", "reason"),
    [
        ("Aa1!aaa", "at least 8 characters"),
        ("Aa1!" + "a" * 125, "must not exceed 128 characters"),
        ("str0ng!password", "uppercase letter"),
        ("STR0NG!PASSWORD", "lowercase letter"),
        ("Strong!Password", "number"),
        ("Str0ngPassword", "special character"),
        ("", "at least 8 characters"),
    ],
    ids=["7-chars", "129-chars", "no-uppercase", "no-lowercase", "no-digit", "no-special", "empty"],
)
def test_policy_rejects_passwords_that_break_a_rule(password: str, reason: str) -> None:
    with pytest.raises(ValueError, match=reason):
        validate_password_policy(password)


# --- Argon2id hashing ------------------------------------------------------------------------


def test_hash_is_argon2id_with_at_least_owasp_strength() -> None:
    parameters = extract_parameters(hash_password(VALID_PASSWORD))

    assert parameters.type is Type.ID
    assert parameters.memory_cost >= OWASP_MIN_MEMORY_KIB
    assert parameters.time_cost >= OWASP_MIN_TIME_COST


def test_hash_never_contains_the_password() -> None:
    assert VALID_PASSWORD not in hash_password(VALID_PASSWORD)


def test_same_password_hashes_differently_each_time() -> None:
    # A random salt per hash: equal passwords cannot be spotted by comparing hashes.
    assert hash_password(VALID_PASSWORD) != hash_password(VALID_PASSWORD)


def test_verify_accepts_the_right_password() -> None:
    assert verify_password(VALID_PASSWORD, hash_password(VALID_PASSWORD)) is True


@pytest.mark.parametrize(
    "attempt",
    ["Wr0ng!Password", "str0ng!password", VALID_PASSWORD + " ", ""],
    ids=["different", "different-case", "trailing-space", "empty"],
)
def test_verify_rejects_any_other_password(attempt: str) -> None:
    assert verify_password(attempt, hash_password(VALID_PASSWORD)) is False


@pytest.mark.parametrize("stored_hash", ["not-a-hash", "", "$argon2id$v=19$broken"])
def test_verify_returns_false_for_a_corrupt_stored_hash(stored_hash: str) -> None:
    assert verify_password(VALID_PASSWORD, stored_hash) is False


def test_dummy_hash_costs_as_much_as_a_real_one() -> None:
    # Login verifies against this hash for unknown emails, so both cases take the same time.
    dummy = extract_parameters(DUMMY_PASSWORD_HASH)
    real = extract_parameters(hash_password(VALID_PASSWORD))

    assert dummy == real
    assert verify_password(VALID_PASSWORD, DUMMY_PASSWORD_HASH) is False


# --- Session tokens --------------------------------------------------------------------------


def make_token(secret: str = SECRET) -> str:
    return create_session_token(USER_ID, RESTAURANT_ID, role="owner", secret_key=secret)


def verify(token: str, secret: str = SECRET) -> dict[str, object] | None:
    return verify_session_token(token, secret_key=secret, max_age=60)


def test_token_round_trips_user_restaurant_and_role() -> None:
    data = verify(make_token())

    assert data is not None
    assert (data["user_id"], data["restaurant_id"], data["role"]) == (
        USER_ID,
        RESTAURANT_ID,
        "owner",
    )


def test_every_token_is_unique() -> None:
    assert make_token() != make_token()


def test_only_the_issued_signature_encoding_is_accepted_for_revocation() -> None:
    assert verify(make_token() + "=") is None


def test_session_hash_is_stable_and_does_not_reveal_the_token() -> None:
    token = make_token()

    assert hash_session_token(token) == hash_session_token(token)
    assert token not in hash_session_token(token)


RENDER_PROXY = "10.0.0.5"
BEHIND_RENDER = {"client_ip_header": "CF-Connecting-IP", "trusted_proxy_ips": ["10.0.0.0/8"]}


def client_ip(peer: str | None, headers: dict[str, str], **settings: object) -> str:
    raw_headers = [(name.lower().encode(), value.encode()) for name, value in headers.items()]
    request = Request(
        {
            "type": "http",
            "headers": raw_headers,
            "client": None if peer is None else (peer, 50000),
        }
    )
    config = Settings.model_validate({"database_url": "postgresql://u:p@localhost/db", **settings})
    return get_client_ip(request, config)


def test_client_ip_ignores_forwarded_headers_by_default() -> None:
    headers = {"X-Forwarded-For": "203.0.113.99", "CF-Connecting-IP": "203.0.113.98"}

    assert client_ip("127.0.0.1", headers) == "127.0.0.1"


def test_forwarded_chain_cannot_be_configured_as_a_trusted_client_address() -> None:
    with pytest.raises(ValidationError, match="client_ip_header"):
        client_ip(RENDER_PROXY, {}, client_ip_header="X-Forwarded-For")


def test_duplicate_client_ip_headers_fall_back_to_the_peer() -> None:
    headers = {"CF-Connecting-IP": "203.0.113.5", "cf-connecting-ip": "203.0.113.6"}
    assert client_ip(RENDER_PROXY, headers, **BEHIND_RENDER) == RENDER_PROXY


def test_client_ip_accepts_only_an_unscoped_ipv6_address() -> None:
    assert (
        client_ip(RENDER_PROXY, {"CF-Connecting-IP": "2001:db8::1"}, **BEHIND_RENDER)
        == "2001:db8::1"
    )
    assert (
        client_ip(RENDER_PROXY, {"CF-Connecting-IP": "fe80::1%eth0"}, **BEHIND_RENDER)
        == RENDER_PROXY
    )


def test_client_ip_reads_the_proxy_header_from_render_and_never_x_forwarded_for() -> None:
    headers = {"CF-Connecting-IP": "203.0.113.5", "X-Forwarded-For": "198.51.100.1, 203.0.113.5"}

    assert client_ip(RENDER_PROXY, headers, **BEHIND_RENDER) == "203.0.113.5"
    assert client_ip(RENDER_PROXY, {"X-Forwarded-For": "198.51.100.1"}, **BEHIND_RENDER) == (
        RENDER_PROXY
    )


@pytest.mark.parametrize(
    ("peer", "header", "settings", "expected"),
    [
        ("198.51.100.9", "203.0.113.5", BEHIND_RENDER, "198.51.100.9"),
        (RENDER_PROXY, "not-an-ip", BEHIND_RENDER, RENDER_PROXY),
        (RENDER_PROXY, "203.0.113.5", {"client_ip_header": "CF-Connecting-IP"}, RENDER_PROXY),
        ("testclient", "203.0.113.5", BEHIND_RENDER, "testclient"),
        (None, "203.0.113.5", BEHIND_RENDER, "unknown"),
    ],
    ids=["direct-client", "invalid-header", "no-trusted-proxy", "peer-not-an-ip", "no-peer"],
)
def test_client_ip_falls_back_to_the_peer_unless_a_trusted_proxy_sent_a_valid_ip(
    peer: str | None, header: str, settings: dict[str, object], expected: str
) -> None:
    assert client_ip(peer, {"CF-Connecting-IP": header}, **settings) == expected


def test_token_signed_with_another_secret_is_rejected() -> None:
    assert verify(make_token(secret=OTHER_SECRET)) is None


def test_token_with_a_swapped_payload_is_rejected() -> None:
    # Tokens end in ".timestamp.signature"; a payload cannot be moved under another signature.
    forged = create_session_token(USER_ID, "another-restaurant", secret_key=SECRET)
    payload = forged.rsplit(".", 2)[0]
    _, timestamp, signature = make_token().rsplit(".", 2)

    assert verify(f"{payload}.{timestamp}.{signature}") is None


@pytest.mark.parametrize("token", ["", "garbage", "a.b.c"])
def test_malformed_token_is_rejected(token: str) -> None:
    assert verify(token) is None


def test_expired_token_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    token = make_token()
    an_hour_later = int(time.time()) + 3600
    monkeypatch.setattr(TimestampSigner, "get_timestamp", lambda _self: an_hour_later)

    assert verify(token) is None
