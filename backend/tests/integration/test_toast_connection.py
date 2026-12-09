# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Connecting Toast end to end: real owner sessions, a real database and a fake Toast."""

import base64
from collections.abc import Callable
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, text

from app.api.pos import toast_connection
from app.core import encryption
from app.core.config import Settings
from app.core.database import migrate_up
from app.core.encryption import decrypt_secret
from app.integrations.pos.models import PosLocation
from app.integrations.pos.toast.client import ToastCredentials
from app.integrations.pos.toast.locations import RESTAURANTS_PATH, find_toast_locations
from app.integrations.pos.toast.token_store import ToastTokenStore
from tests.unit.toast_fakes import BASE_URL, FakeToast

CONNECTION = "/api/pos/toast/connection"
CREDENTIALS = "/api/pos/credentials"
SECRET = "private-client-secret"


@pytest.fixture(autouse=True)
def fake_toast_and_key(monkeypatch: pytest.MonkeyPatch) -> None:
    key = SecretStr(base64.urlsafe_b64encode(bytes(range(32))).decode())
    settings = Settings(_env_file=None, pos_credentials_encryption_key=key)
    monkeypatch.setattr(encryption, "get_settings", lambda: settings)
    toast = FakeToast()
    toast.reply(
        RESTAURANTS_PATH,
        httpx2.Response(
            200, json=[{"restaurantGuid": "guid-1", "restaurantName": "Mykonos Grill - Boca NEW"}]
        ),
    )

    def find_with_fake_toast(
        credentials: ToastCredentials,
        *,
        base_url: str,
        transport: object = None,
        token_store: ToastTokenStore | None = None,
    ) -> list[PosLocation]:
        return find_toast_locations(
            credentials,
            base_url=BASE_URL,
            transport=httpx2.MockTransport(toast._handle),
            sleep=toast.sleep,
            clock=toast.clock,
            token_store=token_store,
        )

    monkeypatch.setattr(toast_connection, "find_toast_locations", find_with_fake_toast)


def stored(engine: Engine) -> list[dict[str, Any]]:
    with engine.connect() as db:
        rows = db.execute(
            text(
                "SELECT restaurant_id, provider, location_id, location_name, client_id,"
                " client_secret FROM pos_connections ORDER BY client_id"
            )
        ).mappings()
        return [dict(row) for row in rows]


def test_owner_connects_sees_only_their_restaurant_and_disconnects(
    make_client: Callable[[], TestClient],
    sign_up_owner: Callable[[TestClient, str], dict[str, Any]],
    migrated_engine: Engine,
) -> None:
    owner = make_client()
    restaurant_id = sign_up_owner(owner, "owner@example.com")["restaurant_id"]
    other = make_client()
    sign_up_owner(other, "other@example.com")

    response = owner.put(CONNECTION, json={"client_id": "my-client", "client_secret": SECRET})

    assert response.status_code == 200, response.text
    [saved] = stored(migrated_engine)
    assert (str(saved["restaurant_id"]), saved["provider"]) == (restaurant_id, "TOAST")
    assert (saved["location_id"], saved["location_name"]) == ("guid-1", "Mykonos Grill - Boca NEW")
    assert saved["client_id"] == "my-client"
    assert SECRET not in saved["client_secret"]
    assert (
        decrypt_secret(saved["client_secret"], context="pos_credentials:TOAST:client_secret")
        == SECRET
    )

    assert owner.get(CONNECTION).json() == {
        "location_id": "guid-1",
        "location_name": "Mykonos Grill - Boca NEW",
    }
    assert other.get(CONNECTION).status_code == 404

    # Connecting again replaces the restaurant's connection instead of adding a second one.
    assert (
        owner.put(CONNECTION, json={"client_id": "new-client", "client_secret": SECRET}).status_code
        == 200
    )
    assert [row["client_id"] for row in stored(migrated_engine)] == ["new-client"]

    assert owner.delete(CONNECTION).status_code == 200
    assert stored(migrated_engine) == []
    assert owner.get(CONNECTION).status_code == 404


def test_each_restaurant_keeps_its_own_login_when_another_one_disconnects(
    make_client: Callable[[], TestClient],
    sign_up_owner: Callable[[TestClient, str], dict[str, Any]],
    migrated_engine: Engine,
) -> None:
    first = make_client()
    sign_up_owner(first, "first@example.com")
    second = make_client()
    second_id = sign_up_owner(second, "second@example.com")["restaurant_id"]
    assert first.put(CONNECTION, json={"client_id": "first", "client_secret": SECRET}).is_success
    assert second.put(CONNECTION, json={"client_id": "second", "client_secret": SECRET}).is_success

    assert first.delete(CONNECTION).status_code == 200

    [left] = stored(migrated_engine)
    assert (str(left["restaurant_id"]), left["client_id"]) == (second_id, "second")
    assert first.get(CONNECTION).status_code == 404
    assert second.get(CONNECTION).status_code == 200


def test_another_owner_can_never_see_or_change_this_restaurants_login(
    make_client: Callable[[], TestClient],
    sign_up_owner: Callable[[TestClient, str], dict[str, Any]],
    migrated_engine: Engine,
) -> None:
    """Every POS credential and connection route acts on the session's restaurant only, even
    when the request names another restaurant in its body or query string."""
    mine = make_client()
    my_id = sign_up_owner(mine, "mine@example.com")["restaurant_id"]
    theirs = make_client()
    their_id = sign_up_owner(theirs, "theirs@example.com")["restaurant_id"]
    assert mine.put(CONNECTION, json={"client_id": "my-client", "client_secret": SECRET}).is_success
    other_secret = "their-secret"
    aimed_at_me = {"restaurant_id": my_id}

    # The other owner sees no login until they connect their own, and then only theirs.
    assert theirs.get(CONNECTION, params=aimed_at_me).status_code == 404
    assert theirs.get(CREDENTIALS, params={"pos_name": "TOAST", **aimed_at_me}).status_code == 404
    assert theirs.get(f"{CREDENTIALS}/all", params=aimed_at_me).json() == []
    response = theirs.put(
        CONNECTION,
        params=aimed_at_me,
        json={"client_id": "their-client", "client_secret": other_secret, **aimed_at_me},
    )
    assert response.status_code == 200, response.text
    assert [row["client_id"] for row in theirs.get(f"{CREDENTIALS}/all").json()] == ["their-client"]
    assert {str(row["restaurant_id"]): row["client_id"] for row in stored(migrated_engine)} == {
        my_id: "my-client",
        their_id: "their-client",
    }

    # Disconnecting removes only the other owner's own login.
    assert theirs.delete(CONNECTION, params=aimed_at_me).status_code == 200
    [left] = stored(migrated_engine)
    assert (str(left["restaurant_id"]), left["client_id"]) == (my_id, "my-client")
    assert mine.get(CREDENTIALS, params={"pos_name": "TOAST"}).json()["client_id"] == "my-client"
    for response in (mine.get(CONNECTION), mine.get(f"{CREDENTIALS}/all")):
        assert response.status_code == 200
        assert "their-client" not in response.text
        assert other_secret not in response.text


def test_kitchen_managers_cannot_see_or_change_the_connection(
    make_client: Callable[[], TestClient],
    sign_up_owner: Callable[[TestClient, str], dict[str, Any]],
    migrated_engine: Engine,
) -> None:
    owner = make_client()
    sign_up_owner(owner, "owner@example.com")
    assert owner.put(CONNECTION, json={"client_id": "owners", "client_secret": SECRET}).is_success
    with migrated_engine.begin() as db:
        db.execute(text("UPDATE restaurant_memberships SET role = 'kitchen_manager'"))

    for response in (
        owner.get(CONNECTION),
        owner.put(CONNECTION, json={"client_id": "managers", "client_secret": SECRET}),
        owner.delete(CONNECTION),
        owner.get("/api/pos/credentials", params={"pos_name": "TOAST"}),
        owner.get("/api/pos/credentials/all"),
    ):
        assert response.status_code == 403
        assert "owners" not in response.text
    assert [row["client_id"] for row in stored(migrated_engine)] == ["owners"]


def test_location_name_migration_can_run_again(migrated_engine: Engine) -> None:
    migrate_up(migrated_engine)

    with migrated_engine.connect() as db:
        columns = db.execute(
            text(
                "SELECT column_name FROM information_schema.columns"
                " WHERE table_name = 'pos_connections'"
            )
        ).scalars()
        assert "location_name" in set(columns)
