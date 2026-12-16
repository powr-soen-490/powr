# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Application settings, loaded from environment variables and validated at startup."""

import base64
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self
from uuid import UUID

from pydantic import (
    Field,
    HttpUrl,
    IPvAnyNetwork,
    PostgresDsn,
    SecretStr,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

# The repository-root .env is shared with docker-compose. Inside the container this path
# does not exist, and settings come from the environment variables Compose injects.
ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


DEV_SESSION_SECRET_KEY = "dev-secret-key"  # Committed Placeholder
DEPLOYED_ENVIRONMENTS = frozenset({"staging", "production"})


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_ENV_FILE, extra="ignore", hide_input_in_errors=True
    )
    environment: Literal["development", "test", "staging", "production"] = "development"
    database_url: PostgresDsn
    cors_origins: list[str] = ["http://localhost:5173"]
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    flagsmith_server_side_key: SecretStr | None = None
    flagsmith_api_url: str = "https://edge.api.flagsmith.com/api/v1/"

    # No development fallback: POS secret reads/writes require an explicitly configured key.
    pos_credentials_encryption_key: SecretStr | None = None

    @field_validator("pos_credentials_encryption_key")
    @classmethod
    def validate_encryption_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        try:
            decoded = base64.b64decode(value.get_secret_value(), altchars=b"-_", validate=True)
        except ValueError as exc:
            raise ValueError("POS_CREDENTIALS_ENCRYPTION_KEY must be base64-encoded") from exc
        if len(decoded) != 32:
            raise ValueError("POS_CREDENTIALS_ENCRYPTION_KEY must encode exactly 32 bytes")
        return value

    # Toast API host, shown as "API Access URL" on the Toast Web credentials page.
    toast_api_base_url: str = "https://ws-api.toasttab.com"
    # Toast API credentials for local script testing (never use in production)
    toast_client_id: str | None = None
    toast_client_secret: str | None = None
    toast_restaurant_guid: str | None = None
    # The restaurant (its id in the local database) the Toast scripts act for: when it is
    # connected with TOAST_CLIENT_ID, they reuse its saved token instead of logging in.
    toast_script_restaurant_id: UUID | None = None
    # Local development without Toast: answer every Toast request from the recorded week in
    # backend/dev_data/toast_week instead of calling Toast. Refused when deployed.
    toast_use_recorded_data: bool = False

    # Session & Cookie Security Settings
    session_secret_key: str = DEV_SESSION_SECRET_KEY
    session_cookie_name: str = "powr_session"
    session_max_age_seconds: int = 86400  # 24 hours
    # Must be true in staging/prod (which is enforced below)
    # False lets cookies work over localhost in dev
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # Failed login rate-limiting settings (5 failed attempts per 60 seconds)
    login_max_failed_attempts: int = 5
    login_lockout_window_seconds: int = 60

    # Client IP behind a reverse proxy, used by the rate limits. CLIENT_IP_HEADER is read only on
    # requests whose direct peer is in TRUSTED_PROXY_IPS (JSON list of addresses or CIDR
    # ranges); every other request, and every request while either is unset, uses the peer
    # address. On Render: CF-Connecting-IP from Render's proxy on 10.0.0.0/8.
    client_ip_header: Literal["CF-Connecting-IP"] | None = None
    trusted_proxy_ips: list[IPvAnyNetwork] = []

    # Failed invite accepts (unknown, expired or used links) allowed per client IP and window
    invite_accept_max_failed_attempts: int = 10
    invite_accept_window_seconds: int = 900

    password_reset_email_limit: int = Field(default=3, gt=0)
    password_reset_request_ip_limit: int = Field(default=20, gt=0)
    password_reset_request_window_seconds: int = Field(default=3600, gt=0)
    password_reset_submit_ip_limit: int = Field(default=10, gt=0)
    password_reset_submit_window_seconds: int = Field(default=900, gt=0)
    # Access requests from the landing page allowed per client IP and window (issue #234)
    access_request_ip_limit: int = Field(default=10, gt=0)
    access_request_window_seconds: int = Field(default=3600, gt=0)
    frontend_base_url: HttpUrl | None = None

    @model_validator(mode="after")
    def _validate_frontend_base_url(self) -> Self:
        url = self.frontend_base_url
        if url is None:
            return self
        if url.username or url.password or url.path != "/" or url.query or url.fragment:
            raise ValueError("FRONTEND_BASE_URL must be a frontend origin")
        if self.environment in DEPLOYED_ENVIRONMENTS and url.scheme != "https":
            raise ValueError("FRONTEND_BASE_URL must use HTTPS in staging and production")
        return self

    # EULA version a new account must accept; keep in sync with EULA_VERSION in
    # frontend/src/lib/eula.ts
    current_eula_version: str = "1.1"

    # Transactional email (app/modules/email). "fake" records emails instead of sending them,
    # for local development and tests; "resend" sends through Resend (resend.com).
    email_provider: Literal["fake", "resend"] = "fake"
    # Never logged: SecretStr prints as '**********'.
    resend_api_key: SecretStr | None = None
    # Sender shown to recipients, e.g. "powr <no-reply@mail.example.com>". With Resend, its
    # domain must be verified in the Resend dashboard.
    email_from: str | None = None

    git_commit: str | None = Field(default=None, validation_alias="RENDER_GIT_COMMIT")

    @model_validator(mode="after")
    def _require_resend_settings(self) -> Self:
        """Refuse to start with Resend selected but no API key or sender to send with."""
        if self.email_provider != "resend":
            return self
        if self.resend_api_key is None or not self.resend_api_key.get_secret_value():
            raise ValueError("RESEND_API_KEY must be set when EMAIL_PROVIDER=resend")
        if not self.email_from:
            raise ValueError("EMAIL_FROM must be set when EMAIL_PROVIDER=resend")
        return self

    @model_validator(mode="after")
    def _require_safe_settings_when_deployed(self) -> Self:
        """Refuse to start a deployed environment with the committed development defaults."""
        if self.environment not in DEPLOYED_ENVIRONMENTS:
            return self
        if self.session_secret_key == DEV_SESSION_SECRET_KEY:
            raise ValueError(
                "SESSION_SECRET_KEY must be set to a private value "
                f"when ENVIRONMENT={self.environment}"
            )
        if not self.cookie_secure:
            raise ValueError(f"COOKIE_SECURE must be true when ENVIRONMENT={self.environment}")
        if self.toast_use_recorded_data:
            raise ValueError(
                f"TOAST_USE_RECORDED_DATA must be false when ENVIRONMENT={self.environment}"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
