# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #174: logged-out sessions and the login limit survive a restart,
expired records are deleted at startup, and behind Render's proxy a fake X-Forwarded-For header
can't move a client out of its rate-limit bucket."""

from collections.abc import Callable
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.core.config import Settings, get_settings
from app.main import create_app
from tests import conftest

SignUp = Callable[[TestClient, str], dict[str, Any]]

EMAIL = "john@example.com"
CREDENTIALS = {"email": EMAIL, "password": conftest.TEST_PASSWORD}
WRONG_CREDENTIALS = {"email": EMAIL, "password": "Wr0ng!pw"}
RENDER_PROXY = ("10.0.0.5", 50000)


def start_app(engine: Engine, **overrides: Any) -> FastAPI:
    """A new app on the same database, the way Render starts one after a deploy or idle stop:
    nothing in memory carries over from the previous one."""
    url = engine.url.render_as_string(hide_password=False)
    settings = Settings.model_validate({"database_url": url, **overrides})
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    return app


def test_a_logged_out_cookie_is_still_refused_after_a_restart(
    migrated_engine: Engine, sign_up_owner: SignUp
) -> None:
    cookie_name = get_settings().session_cookie_name
    before = start_app(migrated_engine)
    with TestClient(before) as logged_out, TestClient(before) as still_signed_in:
        sign_up_owner(logged_out, EMAIL)
        assert still_signed_in.post("/api/auth/login", json=CREDENTIALS).status_code == 200
        revoked_token = logged_out.cookies[cookie_name]
        active_token = still_signed_in.cookies[cookie_name]
        assert logged_out.post("/api/auth/logout").status_code == 200

    with TestClient(start_app(migrated_engine)) as after_restart:
        after_restart.cookies.set(cookie_name, revoked_token)
        assert after_restart.get("/api/auth/me").status_code == 401
        # The other session was not logged out, so the restart alone doesn't end it.
        after_restart.cookies.set(cookie_name, active_token)
        assert after_restart.get("/api/auth/me").status_code == 200


def test_the_login_limit_still_applies_after_a_restart(
    migrated_engine: Engine, sign_up_owner: SignUp
) -> None:
    with TestClient(start_app(migrated_engine)) as before:
        sign_up_owner(before, EMAIL)
        for _ in range(get_settings().login_max_failed_attempts):
            before.post("/api/auth/login", json=WRONG_CREDENTIALS)

    with TestClient(start_app(migrated_engine)) as after_restart:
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
    with TestClient(start_app(migrated_engine)):
        pass

    with migrated_engine.connect() as connection:
        sessions = connection.execute(text("SELECT token_hash FROM revoked_sessions")).scalars()
        emails = connection.execute(text("SELECT email FROM failed_login_attempts")).scalars()
        assert (list(sessions), list(emails)) == (["a" * 64], ["new@example.com"])


def test_a_fake_x_forwarded_for_cannot_bypass_the_login_limit_behind_render(
    migrated_engine: Engine, sign_up_owner: SignUp
) -> None:
    app = start_app(
        migrated_engine, client_ip_header="CF-Connecting-IP", trusted_proxy_ips=["10.0.0.0/8"]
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
