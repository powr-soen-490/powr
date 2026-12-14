# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Authenticated encryption and POS persistence tests without external services."""

import base64
import logging
import sqlite3
from collections.abc import Iterator
from datetime import datetime
from uuid import UUID, uuid4

import pytest
from pydantic import PostgresDsn, SecretStr, ValidationError
from pydantic_settings import SettingsConfigDict
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core import encryption
from app.core.config import Settings
from app.integrations.pos.models import PosLocation
from app.integrations.pos.toast.client import ToastCredentials
from app.integrations.pos.toast.token_store import ToastToken, ToastTokenStore
from app.modules.pos import connection_service, credential_service
from app.schemas.pos import PosCredentialsResponse

CONTEXT = "pos_credentials:TOAST:client_secret"
TEST_KEY = base64.urlsafe_b64encode(bytes(range(32))).decode()

# SQLite stores the restaurant ids the service is given as text.
sqlite3.register_adapter(UUID, str)


class EncryptionTestSettings(Settings):
    """Keep encryption tests independent of the repository's local .env file."""

    model_config = SettingsConfigDict(env_file=None)


@pytest.fixture(autouse=True)
def encryption_settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    settings = EncryptionTestSettings(
        database_url=PostgresDsn("postgresql://powr:powr@localhost/powr_test"),
        pos_credentials_encryption_key=SecretStr(TEST_KEY),
    )
    monkeypatch.setattr(encryption, "get_settings", lambda: settings)
    return settings


@pytest.fixture
def db() -> Iterator[Session]:
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE restaurants (id TEXT PRIMARY KEY, archived_at TEXT)"))
        connection.execute(
            text("""
            CREATE TABLE pos_connections (
                id TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
                restaurant_id TEXT NOT NULL REFERENCES restaurants (id),
                provider TEXT NOT NULL,
                location_id TEXT NOT NULL,
                location_name TEXT,
                client_id TEXT NOT NULL,
                client_secret TEXT NOT NULL,
                access_token TEXT,
                expires_at TEXT,
                needs_reconnect BOOLEAN NOT NULL DEFAULT 0,
                UNIQUE (restaurant_id, provider)
            )
        """)
        )
    try:
        with Session(engine) as session:
            yield session
    finally:
        engine.dispose()


def add_restaurant(db: Session) -> UUID:
    restaurant_id = uuid4()
    db.execute(text("INSERT INTO restaurants (id) VALUES (:id)"), {"id": restaurant_id})
    db.commit()
    return restaurant_id


@pytest.fixture
def restaurant(db: Session) -> UUID:
    return add_restaurant(db)


def connect(
    db: Session,
    restaurant_id: UUID,
    client_id: str = "client",
    secret: str = "secret",
    token: str | None = None,
) -> None:
    """Connect the restaurant to Toast as if Toast accepted the login (and gave ``token``)."""

    def find_locations(credentials: ToastCredentials, store: ToastTokenStore) -> list[PosLocation]:
        if token is not None:
            store.save(ToastToken(access_token=token, expires_at=None))
        return [PosLocation(location_id="guid", name="Mykonos Grill")]

    connection_service.connect_toast(
        db,
        restaurant_id=restaurant_id,
        client_id=client_id,
        client_secret=secret,
        find_locations=find_locations,
    )


def save_token(db: Session, restaurant_id: UUID, client_id: str, token: str) -> bool:
    return credential_service.save_access_token(
        db,
        restaurant_id=restaurant_id,
        provider="TOAST",
        client_id=client_id,
        access_token=token,
        expires_at=None,
    )


def saved(db: Session, restaurant_id: UUID) -> credential_service.SavedLogin:
    login = credential_service.get_saved_login(db, restaurant_id, "TOAST")
    assert login is not None
    return login


@pytest.mark.parametrize("value", ["client-secret", "", "sëcret 🔑"])
def test_encryption_round_trip_uses_distinct_nonces(value: str) -> None:
    first = encryption.encrypt_secret(value, context=CONTEXT)
    second = encryption.encrypt_secret(value, context=CONTEXT)

    assert first.startswith(encryption.ENVELOPE_PREFIX)
    assert first != second
    assert encryption.decrypt_secret(first, context=CONTEXT) == value
    assert encryption.decrypt_secret(second, context=CONTEXT) == value


@pytest.mark.parametrize("offset", [0, 12, -1])
def test_nonce_ciphertext_and_tag_tampering_are_rejected(offset: int) -> None:
    encrypted = encryption.encrypt_secret("client-secret", context=CONTEXT)
    payload = bytearray(base64.urlsafe_b64decode(encrypted[len(encryption.ENVELOPE_PREFIX) :]))
    payload[offset] ^= 1
    tampered = encryption.ENVELOPE_PREFIX + base64.urlsafe_b64encode(payload).decode()

    with pytest.raises(encryption.SecretEncryptionError):
        encryption.decrypt_secret(tampered, context=CONTEXT)


@pytest.mark.parametrize(
    "context", ["pos_credentials:SQUARE:client_secret", "pos_credentials:TOAST:access_token"]
)
def test_encrypted_values_cannot_be_swapped_between_providers_or_fields(context: str) -> None:
    encrypted = encryption.encrypt_secret("client-secret", context=CONTEXT)

    with pytest.raises(encryption.SecretEncryptionError):
        encryption.decrypt_secret(encrypted, context=context)


def test_wrong_key_is_rejected(encryption_settings: Settings) -> None:
    encrypted = encryption.encrypt_secret("client-secret", context=CONTEXT)
    encryption_settings.pos_credentials_encryption_key = SecretStr(
        base64.urlsafe_b64encode(bytes(reversed(range(32)))).decode()
    )

    with pytest.raises(encryption.SecretEncryptionError):
        encryption.decrypt_secret(encrypted, context=CONTEXT)


@pytest.mark.parametrize(
    "value", ["plaintext-secret", "aes256gcm:v2:AAAA", "aes256gcm:v1:@@@", "aes256gcm:v1:AAAA"]
)
def test_plaintext_unknown_versions_and_malformed_values_are_rejected(value: str) -> None:
    with pytest.raises(encryption.SecretEncryptionError):
        encryption.decrypt_secret(value, context=CONTEXT)


@pytest.mark.parametrize("value", ["not base64", "", base64.urlsafe_b64encode(bytes(16)).decode()])
def test_invalid_keys_are_rejected_without_exposing_the_key(value: str) -> None:
    with pytest.raises(ValidationError) as raised:
        EncryptionTestSettings(
            database_url=PostgresDsn("postgresql://powr:powr@localhost/powr_test"),
            pos_credentials_encryption_key=SecretStr(value),
        )
    assert "input_value" not in str(raised.value)


def test_connecting_encrypts_the_login_and_summaries_keep_it_secret(
    db: Session, restaurant: UUID
) -> None:
    connect(db, restaurant, token="token")

    stored = db.execute(text("SELECT * FROM pos_connections")).mappings().one()
    assert stored["client_secret"] != "secret"
    assert stored["access_token"] != "token"
    login = saved(db, restaurant)
    assert (login.client_secret, login.access_token) == ("secret", "token")
    assert login.connection.restaurant_id == restaurant
    assert "secret" not in repr(login) and "token" not in repr(login)
    summary = credential_service.get_login_summary(db, restaurant, "TOAST")
    response = PosCredentialsResponse.model_validate(summary).model_dump()
    assert set(response) == {"id", "pos_name", "client_id", "needs_reconnect"}
    assert [
        row["client_id"] for row in credential_service.list_login_summaries(db, restaurant)
    ] == ["client"]


def test_reconnecting_encrypts_the_new_secret_and_forgets_the_old_login(
    db: Session, restaurant: UUID
) -> None:
    connect(db, restaurant, token="token")
    credential_service.mark_needs_reconnect(
        db, restaurant_id=restaurant, provider="TOAST", client_id="client"
    )

    connect(db, restaurant, client_id="updated", secret="latest")

    stored = db.execute(text("SELECT * FROM pos_connections")).mappings().one()
    assert stored["client_secret"].startswith(encryption.ENVELOPE_PREFIX)
    login = saved(db, restaurant)
    assert (login.client_id, login.client_secret) == ("updated", "latest")
    assert login.access_token is None
    assert not login.needs_reconnect


def test_null_access_token_is_supported(db: Session, restaurant: UUID) -> None:
    connect(db, restaurant)
    assert saved(db, restaurant).access_token is None


def test_missing_key_prevents_connecting_but_allows_summaries(
    db: Session, restaurant: UUID, encryption_settings: Settings
) -> None:
    encryption_settings.pos_credentials_encryption_key = None
    with pytest.raises(credential_service.ConnectionStorageError):
        connect(db, restaurant)
    assert db.execute(text("SELECT count(*) FROM pos_connections")).scalar_one() == 0
    assert credential_service.list_login_summaries(db, restaurant) == []


def test_tampered_database_values_fail_closed(db: Session, restaurant: UUID) -> None:
    connect(db, restaurant)
    db.execute(text("UPDATE pos_connections SET client_secret = 'plaintext-secret'"))
    db.commit()
    with pytest.raises(credential_service.ConnectionStorageError):
        credential_service.get_saved_login(db, restaurant, "TOAST")


def test_a_login_token_is_saved_encrypted(db: Session, restaurant: UUID) -> None:
    # The expiry's time zone needs PostgreSQL; see tests/integration/test_toast_token_storage.py.
    connect(db, restaurant)

    assert save_token(db, restaurant, "client", "token") is True

    stored = db.execute(text("SELECT access_token FROM pos_connections")).scalar_one()
    assert stored.startswith(encryption.ENVELOPE_PREFIX)
    assert saved(db, restaurant).access_token == "token"


def test_a_token_from_replaced_credentials_is_not_saved(db: Session, restaurant: UUID) -> None:
    connect(db, restaurant, client_id="new-client", token="new")

    assert save_token(db, restaurant, "old-client", "old") is False

    assert saved(db, restaurant).access_token == "new"


def test_an_expiry_without_a_time_zone_is_refused(db: Session, restaurant: UUID) -> None:
    connect(db, restaurant)

    with pytest.raises(ValueError, match="timezone-aware"):
        credential_service.save_access_token(
            db,
            restaurant_id=restaurant,
            provider="TOAST",
            client_id="client",
            access_token="token",
            expires_at=datetime(2026, 11, 17, 20, 0),
        )


def test_rejected_credentials_need_a_reconnect_and_lose_their_token(
    db: Session, restaurant: UUID
) -> None:
    connect(db, restaurant, token="token")

    assert credential_service.mark_needs_reconnect(
        db, restaurant_id=restaurant, provider="TOAST", client_id="client"
    )

    login = saved(db, restaurant)
    assert login.needs_reconnect
    assert login.access_token is None


def test_replaced_credentials_are_not_flagged_by_an_old_login(
    db: Session, restaurant: UUID
) -> None:
    connect(db, restaurant, client_id="new-client")

    assert not credential_service.mark_needs_reconnect(
        db, restaurant_id=restaurant, provider="TOAST", client_id="old-client"
    )

    assert not saved(db, restaurant).needs_reconnect


def test_each_restaurant_only_reads_and_changes_its_own_login(
    db: Session, restaurant: UUID
) -> None:
    other = add_restaurant(db)
    connect(db, restaurant, client_id="shared", secret="mine", token="my-token")
    connect(db, other, client_id="shared", secret="theirs", token="their-token")

    save_token(db, restaurant, "shared", "my-new-token")
    credential_service.mark_needs_reconnect(
        db, restaurant_id=restaurant, provider="TOAST", client_id="shared"
    )
    connection_service.disconnect_toast(db, restaurant_id=restaurant)

    assert credential_service.get_saved_login(db, restaurant, "TOAST") is None
    theirs = saved(db, other)
    assert (theirs.client_secret, theirs.access_token) == ("theirs", "their-token")
    assert not theirs.needs_reconnect


def test_an_archived_restaurants_login_is_never_read(db: Session, restaurant: UUID) -> None:
    connect(db, restaurant, token="token")
    db.execute(
        text("UPDATE restaurants SET archived_at = '2026-12-01' WHERE id = :id"), {"id": restaurant}
    )
    db.commit()

    assert credential_service.get_saved_login(db, restaurant, "TOAST") is None
    assert credential_service.get_login_summary(db, restaurant, "TOAST") is None
    assert credential_service.list_login_summaries(db, restaurant) == []
    assert connection_service.get_toast_connection(db, restaurant) is None


def test_connect_logs_a_first_connect_and_a_reconnect_differently(
    db: Session, restaurant: UUID, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger=connection_service.__name__)

    connect(db, restaurant)
    connect(db, restaurant, client_id="updated", secret="latest")

    messages = [record.getMessage() for record in caplog.records]
    assert messages[0].startswith("Toast connected (")
    assert messages[1].startswith("Toast reconnected, replacing the previous login (")
    assert all(str(restaurant) in message for message in messages)
    for private in ("secret", "latest", "client", "updated"):
        assert not any(private in message for message in messages)


def test_disconnect_logs_when_nothing_was_connected(
    db: Session, restaurant: UUID, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger=connection_service.__name__)
    connect(db, restaurant)
    caplog.clear()

    connection_service.disconnect_toast(db, restaurant_id=restaurant)
    connection_service.disconnect_toast(db, restaurant_id=restaurant)

    assert [record.getMessage() for record in caplog.records] == [
        f"Toast disconnected (restaurant_id={restaurant})",
        f"Toast disconnect: Toast was not connected (restaurant_id={restaurant})",
    ]
