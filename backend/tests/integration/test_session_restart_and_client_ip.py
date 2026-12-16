# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #174: logged-out sessions and the login limit survive a restart,
expired records are deleted at startup, and behind Render's proxy a fake X-Forwarded-For header
can't move a client out of its rate-limit bucket."""

import multiprocessing
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import URL, Engine, text

from app.core.config import Settings, get_settings
from app.main import create_app
from tests import conftest

SignUp = Callable[[TestClient, str], dict[str, Any]]

EMAIL = "john@example.com"
CREDENTIALS = {"email": EMAIL, "password": conftest.TEST_PASSWORD}
WRONG_CREDENTIALS = {"email": EMAIL, "password": "Wr0ng!pw"}
RENDER_PROXY = ("10.0.0.5", 50000)


def start_app(database_url: URL, **overrides: Any) -> FastAPI:
    """Build a new app and connection pool on the same test database."""
    url = database_url.render_as_string(hide_password=False)
    settings = Settings.model_validate({"database_url": url, **overrides})
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    return app


def session_statuses(database_url: URL, revoked: str, active: str) -> tuple[int, int]:
    with TestClient(start_app(database_url)) as client:
        cookie_name = get_settings().session_cookie_name
        client.cookies.set(cookie_name, revoked)
        logged_out = client.get("/api/auth/me").status_code
        client.cookies.set(cookie_name, active)
        still_signed_in = client.get("/api/auth/me").status_code
        return logged_out, still_signed_in


def test_a_logged_out_cookie_is_still_refused_after_a_restart(
    migrated_engine: Engine, sign_up_owner: SignUp
) -> None:
    cookie_name = get_settings().session_cookie_name
    with TestClient(start_app(migrated_engine.url)) as before:
        sign_up_owner(before, EMAIL)
        active_token = before.cookies[cookie_name]
        assert before.post("/api/auth/login", json=CREDENTIALS).status_code == 200
        revoked_token = before.cookies[cookie_name]
        assert before.post("/api/auth/logout").status_code == 200

    # A second FastAPI instance alone would still share a module-level revocation cache.
    with ProcessPoolExecutor(
        max_workers=1, mp_context=multiprocessing.get_context("spawn")
    ) as pool:
        statuses = pool.submit(session_statuses, migrated_engine.url, revoked_token, active_token)
        assert statuses.result() == (401, 200)


def test_the_login_limit_still_applies_after_a_restart(
    migrated_engine: Engine, sign_up_owner: SignUp
) -> None:
    with TestClient(start_app(migrated_engine.url)) as before:
        sign_up_owner(before, EMAIL)
        limit = get_settings().login_max_failed_attempts
        for attempt in range(1, limit + 1):
            response = before.post("/api/auth/login", json=WRONG_CREDENTIALS)
            assert response.status_code == (429 if attempt == limit else 401)

    with TestClient(start_app(migrated_engine.url)) as after_restart:
        assert after_restart.post("/api/auth/login", json=CREDENTIALS).status_code == 429


def test_startup_deletes_expired_logged_out_sessions_and_failed_logins(
    migrated_engine: Engine,
) -> None:
    with migrated_engine.begin() as connection:
        connection.execute(
            text("""
                INSERT INTO revoked_sessions (token_hash, expires_at) VALUES
                    (:expired, CURRENT_TIMESTAMP - INTERVAL '1 second'),
                    (:active, CURRENT_TIMESTAMP + INTERVAL '1 hour')
            """),
            {"expired": "e" * 64, "active": "a" * 64},
        )
        connection.execute(
            text("""
                INSERT INTO failed_login_attempts (client_ip, email, occurred_at) VALUES
                    ('203.0.113.1', 'old@example.com', CURRENT_TIMESTAMP - INTERVAL '1 day'),
                    ('203.0.113.2', 'new@example.com', CURRENT_TIMESTAMP)
            """)
        )

    # Leaving the block waits for the startup checks to finish.
    with TestClient(start_app(migrated_engine.url)):
        pass

    with migrated_engine.connect() as connection:
        sessions = connection.execute(text("SELECT token_hash FROM revoked_sessions")).scalars()
        emails = connection.execute(text("SELECT email FROM failed_login_attempts")).scalars()
        assert (list(sessions), list(emails)) == (["a" * 64], ["new@example.com"])


def test_a_fake_x_forwarded_for_cannot_bypass_the_login_limit_behind_render(
    migrated_engine: Engine, sign_up_owner: SignUp
) -> None:
    app = start_app(
        migrated_engine.url, client_ip_header="CF-Connecting-IP", trusted_proxy_ips=["10.0.0.0/8"]
    )
    attacker = {"CF-Connecting-IP": "203.0.113.5"}
    with TestClient(app, client=RENDER_PROXY) as render:
        sign_up_owner(render, EMAIL)
        for attempt in range(get_settings().login_max_failed_attempts):
            render.post(
                "/api/auth/login",
                json=WRONG_CREDENTIALS,
                headers={**attacker, "X-Forwarded-For": f"198.51.100.{attempt + 1}"},
            )

        locked_out = render.post(
            "/api/auth/login",
            json=CREDENTIALS,
            headers={**attacker, "X-Forwarded-For": "192.0.2.1"},
        )
        someone_else = render.post(
            "/api/auth/login", json=CREDENTIALS, headers={"CF-Connecting-IP": "203.0.113.6"}
        )

    assert locked_out.status_code == 429
    assert someone_else.status_code == 200
    with migrated_engine.connect() as connection:
        counted_ips = connection.execute(
            text("SELECT DISTINCT client_ip FROM failed_login_attempts")
        ).scalars()
        assert list(counted_ips) == ["203.0.113.5"]


def test_access_requests_have_separate_limits_behind_the_same_proxy(
    migrated_engine: Engine,
) -> None:
    app = start_app(
        migrated_engine.url,
        client_ip_header="CF-Connecting-IP",
        trusted_proxy_ips=["10.0.0.0/8"],
        access_request_ip_limit=1,
    )
    form = {
        "name": "John Doe",
        "email": EMAIL,
        "restaurant_name": "Test Kitchen",
        "city": "Montreal",
        "pos": "toast",
    }
    with TestClient(app, client=RENDER_PROXY) as render:
        first = {"CF-Connecting-IP": "203.0.113.5"}
        second = {"CF-Connecting-IP": "203.0.113.6"}
        url = "/api/access-requests"
        assert render.post(url, json=form, headers=first).status_code == 202
        assert render.post(url, json=form, headers=first).status_code == 429
        assert render.post(url, json=form, headers=second).status_code == 202
