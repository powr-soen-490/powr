# Source-File AI Declaration
# AI contribution: 50% or more AI-generated

import hashlib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient
from itsdangerous import URLSafeTimedSerializer
from sqlalchemy import Engine, text

from app.core.config import get_settings
from app.core.security import SESSION_SALT
from app.integrations.email.fake import FakeEmailSender
from tests.conftest import TEST_PASSWORD, signup_payload

EMAIL = "owner@example.com"
NEW_PASSWORD = "New!Password123"
FORGOT = "/api/auth/forgot-password"
RESET = "/api/auth/reset-password"
LOGIN = "/api/auth/login"
ME = "/api/auth/me"
INVALID_LINK = {"detail": "This reset link is invalid or has expired."}


def _signup(client: TestClient) -> str:
    response = client.post("/api/auth/signup", json=signup_payload(EMAIL))
    assert response.status_code == 201, response.text
    return str(response.json()["user_id"])


def _last_link_token(outbox: FakeEmailSender) -> str:
    message = outbox.sent[-1]
    assert message.to == EMAIL
    url = next(line for line in message.text.splitlines() if "/reset-password#" in line)
    assert url in message.html
    assert urlsplit(url).path == "/reset-password"
    return parse_qs(urlsplit(url).fragment)["token"][0]


def _request_link(client: TestClient, outbox: FakeEmailSender) -> str:
    count = len(outbox.sent)
    response = client.post(FORGOT, json={"email": EMAIL})
    assert response.status_code == 202
    assert len(outbox.sent) == count + 1
    return _last_link_token(outbox)


def test_reset_request_hides_account_existence_and_stores_only_digest(
    make_client: Callable[[], TestClient], migrated_engine: Engine, email_outbox: FakeEmailSender
) -> None:
    client = make_client()
    _signup(client)
    unknown = client.post(FORGOT, json={"email": "unknown@example.com"})
    assert not email_outbox.sent
    known = client.post(FORGOT, json={"email": EMAIL.upper()})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert len(email_outbox.sent) == 1
    token = _last_link_token(email_outbox)
    with migrated_engine.connect() as conn:
        row = conn.execute(
            text("""
            SELECT token_hash, expires_at - statement_timestamp() AS remaining
            FROM password_reset_tokens
        """)
        ).one()
    assert row.token_hash == hashlib.sha256(token.encode()).hexdigest()
    assert 3590 < row.remaining.total_seconds() <= 3600


def test_expired_and_unknown_tokens_have_the_same_response(
    make_client: Callable[[], TestClient], migrated_engine: Engine, email_outbox: FakeEmailSender
) -> None:
    client = make_client()
    _signup(client)
    token = _request_link(client, email_outbox)
    with migrated_engine.begin() as conn:
        conn.execute(text("UPDATE password_reset_tokens SET expires_at = statement_timestamp()"))
    expired = client.post(RESET, json={"token": token, "password": NEW_PASSWORD})
    unknown = client.post(RESET, json={"token": "a" * 43, "password": NEW_PASSWORD})
    assert expired.status_code == unknown.status_code == 400
    assert expired.json() == unknown.json() == INVALID_LINK
    assert client.get(ME).status_code == 200


def test_reset_consumes_links_and_revokes_current_and_preexisting_sessions(
    make_client: Callable[[], TestClient], email_outbox: FakeEmailSender
) -> None:
    first, second, legacy = make_client(), make_client(), make_client()
    user_id = _signup(first)
    assert second.post(LOGIN, json={"email": EMAIL, "password": TEST_PASSWORD}).status_code == 200
    settings = get_settings()
    old_cookie = URLSafeTimedSerializer(settings.session_secret_key, salt=SESSION_SALT).dumps(
        {"user_id": user_id, "restaurant_id": None, "role": None}
    )
    legacy.cookies.set(settings.session_cookie_name, old_cookie)
    assert legacy.get(ME).status_code == 200

    chosen = _request_link(first, email_outbox)
    other = _request_link(first, email_outbox)
    bad_password = first.post(RESET, json={"token": chosen, "password": "weak"})
    assert bad_password.status_code == 422
    response = first.post(RESET, json={"token": chosen, "password": NEW_PASSWORD})
    assert response.status_code == 204
    assert "Max-Age=0" in response.headers["set-cookie"]

    for browser in (first, second, legacy):
        assert browser.get(ME).status_code == 401
    for token in (chosen, other):
        reused = first.post(RESET, json={"token": token, "password": NEW_PASSWORD})
        assert reused.status_code == 400
        assert reused.json() == INVALID_LINK
    assert first.post(LOGIN, json={"email": EMAIL, "password": TEST_PASSWORD}).status_code == 401
    assert first.post(LOGIN, json={"email": EMAIL, "password": NEW_PASSWORD}).status_code == 200
    assert first.get(ME).status_code == 200


def test_only_one_of_two_concurrent_confirmations_can_succeed(
    make_client: Callable[[], TestClient], email_outbox: FakeEmailSender
) -> None:
    first, second = make_client(), make_client()
    _signup(first)
    first_token = _request_link(first, email_outbox)
    second_token = _request_link(first, email_outbox)
    barrier = Barrier(2, timeout=10)

    def confirm(client: TestClient, token: str) -> int:
        barrier.wait()
        return client.post(RESET, json={"token": token, "password": NEW_PASSWORD}).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        first_reset = executor.submit(confirm, first, first_token)
        second_reset = executor.submit(confirm, second, second_token)
        assert sorted([first_reset.result(), second_reset.result()]) == [204, 400]


def test_rate_limits_apply_across_requests_and_ignore_untrusted_forwarding_headers(
    make_client: Callable[[], TestClient], email_outbox: FakeEmailSender
) -> None:
    client = make_client()
    _signup(client)
    for number in range(4):
        response = client.post(FORGOT, json={"email": EMAIL if number % 2 else EMAIL.upper()})
        assert response.status_code == 202
    assert len(email_outbox.sent) == 3

    for number in range(16):
        assert (
            client.post(FORGOT, json={"email": f"unknown{number}@example.com"}).status_code == 202
        )
    signup_other = client.post("/api/auth/signup", json=signup_payload("other@example.com"))
    assert signup_other.status_code == 201
    blocked = client.post(FORGOT, json={"email": "other@example.com"})
    assert blocked.status_code == 202
    assert blocked.json() == response.json()
    assert len(email_outbox.sent) == 3

    for number in range(11):
        attempt = client.post(
            RESET,
            json={"token": "a" * 43, "password": NEW_PASSWORD},
            headers={"X-Forwarded-For": f"192.0.2.{number + 1}"},
        )
        assert attempt.status_code == (400 if number < 10 else 429)
