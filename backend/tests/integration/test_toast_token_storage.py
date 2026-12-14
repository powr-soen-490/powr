# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""The saved Toast access token and the needs_reconnect flag in PostgreSQL (issues #173 and
#205): each restaurant's token lives on its own Toast connection and is only ever read, saved or
dropped for that restaurant."""

import base64
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from app.core import encryption
from app.core.config import Settings
from app.core.database import migrate_up
from app.integrations.pos.toast.token_store import MemoryTokenStore, ToastToken
from app.modules.pos import credential_service, repository, toast_tokens
from app.modules.pos.toast_tokens import SavedToastTokenStore, script_token_store
from tests.integration.helpers import add_restaurant

EXPIRES_AT = datetime(2026, 11, 17, 20, 0, tzinfo=UTC)


KEY = SecretStr(base64.urlsafe_b64encode(bytes(range(32))).decode())


@pytest.fixture(autouse=True)
def encryption_key(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = Settings(_env_file=None, pos_credentials_encryption_key=KEY)
    monkeypatch.setattr(encryption, "get_settings", lambda: settings)


@pytest.fixture
def db(migrated_engine: Engine) -> Iterator[Session]:
    with Session(migrated_engine) as session:
        yield session


@pytest.fixture
def restaurant_id(db: Session) -> uuid.UUID:
    restaurant = add_restaurant(db)
    db.commit()
    return restaurant


def scripts_use(monkeypatch: pytest.MonkeyPatch, database_url: str) -> None:
    """Point script_token_store at this database, like a script reading .env."""
    settings = Settings(
        _env_file=None, database_url=database_url, pos_credentials_encryption_key=KEY
    )
    monkeypatch.setattr(toast_tokens, "get_settings", lambda: settings)


def connect(
    db: Session, restaurant_id: uuid.UUID, client_id: str, token: str | None = None
) -> None:
    """Save the restaurant's Toast connection, as connecting does after Toast accepted it."""
    repository.save_connection(
        db,
        restaurant_id=restaurant_id,
        provider="TOAST",
        location_id="guid",
        location_name="Mykonos Grill",
        client_id=client_id,
        encrypted_client_secret=encryption.encrypt_secret(
            "secret", context="pos_credentials:TOAST:client_secret"
        ),
        encrypted_access_token=None
        if token is None
        else encryption.encrypt_secret(token, context="pos_credentials:TOAST:access_token"),
        expires_at=None if token is None else EXPIRES_AT,
    )
    db.commit()


def save_token(db: Session, restaurant_id: uuid.UUID, client_id: str, token: str) -> bool:
    return credential_service.save_access_token(
        db,
        restaurant_id=restaurant_id,
        provider="TOAST",
        client_id=client_id,
        access_token=token,
        expires_at=EXPIRES_AT,
    )


def saved(db: Session, restaurant_id: uuid.UUID) -> credential_service.SavedLogin:
    login = credential_service.get_saved_login(db, restaurant_id, "TOAST")
    assert login is not None
    return login


def archive(db: Session, restaurant_id: uuid.UUID) -> None:
    db.execute(
        text("UPDATE restaurants SET archived_at = NOW() WHERE id = :id"), {"id": restaurant_id}
    )
    db.commit()


def test_expiry_keeps_its_time_zone_and_the_migration_can_run_again(
    migrated_engine: Engine, db: Session, restaurant_id: uuid.UUID
) -> None:
    connect(db, restaurant_id, "client")
    save_token(db, restaurant_id, "client", "t")

    # A non-UTC session time zone must not shift a saved expiry when the scripts run again.
    montreal = create_engine(
        migrated_engine.url, connect_args={"options": "-c timezone=America/Montreal"}
    )
    try:
        migrate_up(montreal)
    finally:
        montreal.dispose()

    stored = saved(db, restaurant_id)
    assert stored.expires_at == EXPIRES_AT
    assert stored.needs_reconnect is False


def test_reconnecting_clears_the_flag_and_the_old_token(
    db: Session, restaurant_id: uuid.UUID
) -> None:
    connect(db, restaurant_id, "old-client")
    save_token(db, restaurant_id, "old-client", "t")
    credential_service.mark_needs_reconnect(
        db, restaurant_id=restaurant_id, provider="TOAST", client_id="old-client"
    )

    connect(db, restaurant_id, "new-client")

    stored = saved(db, restaurant_id)
    assert (stored.client_id, stored.needs_reconnect) == ("new-client", False)
    assert stored.access_token is None
    assert stored.expires_at is None


def test_connecting_can_save_the_token_from_its_login(
    db: Session, restaurant_id: uuid.UUID
) -> None:
    connect(db, restaurant_id, "client", token="token")

    stored = saved(db, restaurant_id)
    assert stored.access_token == "token"
    assert stored.expires_at == EXPIRES_AT
    assert "token" not in repr(stored) and "secret" not in repr(stored)


def test_a_restaurant_never_reads_or_changes_another_restaurants_token(
    db: Session, restaurant_id: uuid.UUID
) -> None:
    # Both restaurants are connected with the same client ID, as after the shared login of
    # pos_credentials was copied to each of them.
    other = add_restaurant(db, "Other Grill")
    connect(db, restaurant_id, "shared", token="mine")
    connect(db, other, "shared", token="theirs")
    store = SavedToastTokenStore(db, restaurant_id=restaurant_id, client_id="shared", token=None)
    store.load()

    store.save(ToastToken(access_token="my-new-token", expires_at=EXPIRES_AT))
    save_token(db, other, "shared", "their-new-token")
    assert store.load() == ToastToken(access_token="my-new-token", expires_at=EXPIRES_AT)
    store.credentials_rejected()

    assert saved(db, restaurant_id).needs_reconnect is True
    theirs = saved(db, other)
    assert (theirs.access_token, theirs.needs_reconnect) == ("their-new-token", False)


def test_an_archived_restaurants_login_is_never_read(db: Session, restaurant_id: uuid.UUID) -> None:
    connect(db, restaurant_id, "client", token="token")
    store = SavedToastTokenStore(db, restaurant_id=restaurant_id, client_id="client", token=None)
    store.load()

    archive(db, restaurant_id)

    assert credential_service.get_saved_login(db, restaurant_id, "TOAST") is None
    assert store.load() is None
    with pytest.raises(toast_tokens.ToastNotConnectedError):
        toast_tokens.connected_toast_adapter(db, restaurant_id, currency="USD")


def test_a_script_for_the_connected_restaurant_reuses_and_saves_its_token(
    migrated_engine: Engine,
    db: Session,
    restaurant_id: uuid.UUID,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connect(db, restaurant_id, "client", token="t")
    scripts_use(monkeypatch, migrated_engine.url.render_as_string(hide_password=False))

    with script_token_store("client", restaurant_id) as store:
        assert isinstance(store, SavedToastTokenStore)
        assert store.load() == ToastToken(access_token="t", expires_at=EXPIRES_AT)
        store.save(ToastToken(access_token="new", expires_at=EXPIRES_AT))

    assert saved(db, restaurant_id).access_token == "new"


@pytest.mark.parametrize("case", ["another client ID", "no restaurant", "archived"])
def test_a_script_that_cannot_reuse_the_restaurants_login_keeps_its_token_to_itself(
    migrated_engine: Engine,
    db: Session,
    restaurant_id: uuid.UUID,
    monkeypatch: pytest.MonkeyPatch,
    case: str,
) -> None:
    connect(db, restaurant_id, "the-apps-client", token="apps-token")
    if case == "archived":
        archive(db, restaurant_id)
    scripts_use(monkeypatch, migrated_engine.url.render_as_string(hide_password=False))
    client_id = "a-developers-client" if case == "another client ID" else "the-apps-client"

    with script_token_store(client_id, None if case == "no restaurant" else restaurant_id) as store:
        assert isinstance(store, MemoryTokenStore)
        assert store.load() is None
        store.save(ToastToken(access_token="dev", expires_at=None))

    stored = db.execute(text("SELECT access_token FROM pos_connections")).scalar_one()
    context = "pos_credentials:TOAST:access_token"
    assert encryption.decrypt_secret(stored, context=context) == "apps-token"


def test_a_script_without_a_database_still_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    # Port 1 refuses connections, like a laptop where the database is not started.
    scripts_use(monkeypatch, "postgresql://powr:powr@127.0.0.1:1/powr")

    with script_token_store("client", uuid.uuid4()) as store:
        assert isinstance(store, MemoryTokenStore)


def test_the_saved_store_reads_a_token_another_request_saved(
    migrated_engine: Engine, db: Session, restaurant_id: uuid.UUID
) -> None:
    connect(db, restaurant_id, "client")
    first = ToastToken(access_token="first", expires_at=EXPIRES_AT)
    store = SavedToastTokenStore(db, restaurant_id=restaurant_id, client_id="client", token=first)
    assert store.load() == first  # read with the login: no extra query

    with Session(migrated_engine) as other:
        save_token(other, restaurant_id, "client", "newer")

    assert store.load() == ToastToken(access_token="newer", expires_at=EXPIRES_AT)


def test_the_saved_store_has_nothing_to_reuse_after_a_reconnect(
    db: Session, restaurant_id: uuid.UUID
) -> None:
    connect(db, restaurant_id, "old-client")
    store = SavedToastTokenStore(
        db, restaurant_id=restaurant_id, client_id="old-client", token=None
    )
    store.load()
    connect(db, restaurant_id, "new-client")

    assert store.load() is None
