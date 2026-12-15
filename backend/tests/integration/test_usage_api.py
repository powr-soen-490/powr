# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Ingredient usage endpoints through the API on a real database (issue #184)."""

import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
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
from app.modules.usage.forecast_service import build_ingredient_forecast
from app.modules.usage.service import ALL_DAYS, recompute_usage
from tests.integration.usage_helpers import Kitchen

ClientFactory = Callable[[], TestClient]
SignUp = Callable[[TestClient, str], dict[str, Any]]

YESTERDAY = datetime.now(UTC) - timedelta(days=1)
LONG_AGO = datetime(2024, 1, 1, tzinfo=UTC)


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


def test_recalculating_also_rebuilds_the_latest_ingredient_forecast(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    owner = make_client()
    kitchen = mapped_kitchen(owner, sign_up_owner, migrated_engine)
    run_id = kitchen.forecast_run(YESTERDAY.date())
    kitchen.dish_forecast(run_id, "salad", YESTERDAY.date() + timedelta(days=1), ("12", "20", "28"))
    kitchen.db.commit()

    assert owner.post("/api/usage/recompute").status_code == 200

    kitchen.db.rollback()  # see what the API committed
    assert list(kitchen.ingredient_forecast(run_id).values()) == [("480", "800", "1120")]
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


def test_the_overview_is_empty_before_any_sale(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    owner = make_client()
    sign_up_owner(owner, "owner@mykonos.example")

    response = owner.get("/api/usage")

    assert response.status_code == 200, response.text
    assert response.json() == {
        "history_start": None,
        "history_end": None,
        "run": None,
        "coverage": None,
        "ingredients": [],
    }


def test_the_overview_shows_usage_forecast_dishes_and_coverage(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    owner = make_client()
    restaurant_id = uuid.UUID(sign_up_owner(owner, "owner@mykonos.example")["restaurant_id"])
    with Session(migrated_engine) as db:
        kitchen = Kitchen(db, restaurant_id)
        salad, gyro = kitchen.dish("salad"), kitchen.dish("gyro")
        kitchen.dish("spanakopita")  # no recipe
        feta, pita = kitchen.ingredient("Feta"), kitchen.ingredient("Pita", "count", "each")
        kitchen.version(salad, LONG_AGO, {feta: "40"})
        kitchen.version(gyro, LONG_AGO, {feta: "15", pita: "1"})
        kitchen.sell("salad", datetime(2026, 12, 8, 12, tzinfo=UTC), "10", price="90.00")
        kitchen.sell("gyro", datetime(2026, 12, 9, 12, tzinfo=UTC), "4", price="40.00")
        kitchen.sell("spanakopita", datetime(2026, 12, 9, 12, tzinfo=UTC), "1", price="10.00")
        start, end = ALL_DAYS
        recompute_usage(db, restaurant_id=restaurant_id, start=start, end=end)
        run_id = kitchen.forecast_run(date(2026, 12, 9))
        kitchen.dish_forecast(run_id, "salad", date(2026, 12, 10), ("12", "20", "28"))
        build_ingredient_forecast(db, restaurant_id=restaurant_id, run_id=run_id)
        db.commit()

    body = owner.get("/api/usage").json()

    assert (body["history_start"], body["history_end"]) == ("2026-11-10", "2026-12-09")
    assert body["run"]["id"] == str(run_id)
    assert body["run"]["training_end"] == "2026-12-09"
    first, second = body["ingredients"]
    assert (first["name"], first["base_unit"]) == ("Feta", "g")  # forecast need first
    assert [(d["business_date"], Decimal(d["quantity"])) for d in first["history"]] == [
        ("2026-12-08", Decimal(400)),
        ("2026-12-09", Decimal(60)),
    ]
    assert [(d["dish_name"], Decimal(d["quantity"])) for d in first["dishes"]] == [
        ("salad", Decimal(400)),
        ("gyro", Decimal(60)),
    ]
    [day] = first["forecast"]
    assert day["business_date"] == "2026-12-10"
    assert [Decimal(day[q]) for q in ("p10", "p50", "p90")] == [480, 800, 1120]
    assert (second["name"], second["kind"], second["forecast"]) == ("Pita", "count", [])
    coverage = body["coverage"]
    assert Decimal(coverage["mapped_share"]) == Decimal("0.9286")  # $130 of $140
    assert coverage["low_coverage"] is False
    assert [dish["name"] for dish in coverage["top_unmapped"]] == ["spanakopita"]


def test_a_kitchen_manager_can_see_the_overview_but_not_another_restaurants(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    kitchen = mapped_kitchen(make_client(), sign_up_owner, migrated_engine)
    start, end = ALL_DAYS
    recompute_usage(kitchen.db, restaurant_id=kitchen.restaurant_id, start=start, end=end)
    kitchen.db.commit()
    manager = add_kitchen_manager(make_client, migrated_engine, kitchen.restaurant_id)
    stranger = make_client()
    sign_up_owner(stranger, "stranger@other.example")

    assert [i["name"] for i in manager.get("/api/usage").json()["ingredients"]] == ["Feta"]
    assert stranger.get("/api/usage").json()["ingredients"] == []
    kitchen.db.close()


def test_the_overview_needs_a_session(make_client: ClientFactory) -> None:
    assert make_client().get("/api/usage").status_code == 401
