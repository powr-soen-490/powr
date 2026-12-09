# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Ingredient usage endpoints through the API on a real database (issue #184)."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_session_token
from app.modules.usage import repository
from tests.integration.usage_helpers import Kitchen

ClientFactory = Callable[[], TestClient]
SignUp = Callable[[TestClient, str], dict[str, Any]]

YESTERDAY = datetime.now(UTC) - timedelta(days=1)


def add_kitchen_manager(
    make_client: ClientFactory, engine: Engine, restaurant_id: uuid.UUID
) -> TestClient:
    with engine.begin() as connection:
        manager_id = connection.execute(
            text(
                "INSERT INTO users (email, password_hash) VALUES ('kim@x.example', 'x') "
                "RETURNING id"
            )
        ).scalar_one()
        connection.execute(
            text(
                "INSERT INTO restaurant_memberships (user_id, restaurant_id, role) "
                "VALUES (:user_id, :restaurant_id, 'kitchen_manager')"
            ),
            {"user_id": manager_id, "restaurant_id": restaurant_id},
        )
    manager = make_client()
    token = create_session_token(str(manager_id), str(restaurant_id), role="kitchen_manager")
    manager.cookies.set(get_settings().session_cookie_name, token)
    return manager


def mapped_kitchen(owner: TestClient, sign_up_owner: SignUp, engine: Engine) -> Kitchen:
    """A restaurant whose salad (40 g feta) sold 3 yesterday, with no usage saved yet."""
    restaurant_id = uuid.UUID(sign_up_owner(owner, "owner@mykonos.example")["restaurant_id"])
    kitchen = Kitchen(Session(engine), restaurant_id)
    salad = kitchen.dish("salad")
    kitchen.version(salad, YESTERDAY, {kitchen.ingredient("Feta"): "40"})
    kitchen.sell("salad", YESTERDAY, "3")
    kitchen.db.commit()
    return kitchen


def test_an_owner_recalculates_all_usage(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    owner = make_client()
    kitchen = mapped_kitchen(owner, sign_up_owner, migrated_engine)

    response = owner.post("/api/usage/recompute")

    assert response.status_code == 200, response.text
    assert response.json() == {"rows": 1}
    assert list(kitchen.usage().values()) == [Decimal("120")]
    kitchen.db.close()


def test_a_kitchen_manager_cannot_recalculate(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    kitchen = mapped_kitchen(make_client(), sign_up_owner, migrated_engine)
    manager = add_kitchen_manager(make_client, migrated_engine, kitchen.restaurant_id)

    assert manager.post("/api/usage/recompute").status_code == 403
    assert kitchen.usage() == {}
    kitchen.db.close()


def test_recalculating_needs_a_session(make_client: ClientFactory) -> None:
    assert make_client().post("/api/usage/recompute").status_code == 401


def test_a_database_error_is_reported_without_details(
    make_client: ClientFactory,
    sign_up_owner: SignUp,
    migrated_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = make_client()
    sign_up_owner(owner, "owner@mykonos.example")

    def broken(*_: object, **__: object) -> None:
        raise SQLAlchemyError("connection lost")

    monkeypatch.setattr(repository, "insert_usage", broken)

    response = owner.post("/api/usage/recompute")

    assert response.status_code == 500
    assert response.json() == {"detail": "Could not recalculate ingredient usage. Try again."}
