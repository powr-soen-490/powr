# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Saving a recipe through the API redoes that dish's ingredient usage (issue #184 demo):

1. Change the feta quantity in one recipe.
2. Feta usage is recomputed from that version's start onward; earlier sales keep the old one.
"""

import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from tests.integration.usage_helpers import Kitchen

ClientFactory = Callable[[], TestClient]
SignUp = Callable[[TestClient, str], dict[str, Any]]

NOW = datetime.now(UTC)


@pytest.fixture
def owner(make_client: ClientFactory) -> TestClient:
    return make_client()


@pytest.fixture
def kitchen(owner: TestClient, sign_up_owner: SignUp, migrated_engine: Engine) -> Iterator[Kitchen]:
    restaurant_id = uuid.UUID(sign_up_owner(owner, "owner@mykonos.example")["restaurant_id"])
    with Session(migrated_engine) as db:
        yield Kitchen(db, restaurant_id)


def feta_recipe(feta: uuid.UUID, grams: str, **extra: Any) -> dict[str, Any]:
    lines = [{"ingredient_id": str(feta), "quantity": grams, "unit": "g"}]
    return {"lines": lines, "modifier_lines": [], **extra}


def daily_feta(kitchen: Kitchen) -> dict[date, Decimal]:
    kitchen.db.rollback()  # see what the API committed
    return {day: quantity for (day, _dish, _feta), quantity in kitchen.usage().items()}


def test_changing_the_feta_redoes_usage_from_the_new_versions_start(
    owner: TestClient, kitchen: Kitchen
) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    last_week, in_two_days = NOW - timedelta(days=7), NOW + timedelta(days=2)
    kitchen.sell("salad", last_week, "2")
    # A sale stamped after tomorrow stands in for one that will be imported later.
    kitchen.sell("salad", in_two_days, "1")
    kitchen.db.commit()
    path = f"/api/menu-items/{salad}/recipe"

    # Mapping the salad today also covers last week's sales: it is its first version.
    assert owner.put(path, json=feta_recipe(feta, "40")).status_code == 201
    assert daily_feta(kitchen) == {
        last_week.date(): Decimal("80"),
        in_two_days.date(): Decimal("40"),
    }

    # 1. Change the feta, starting tomorrow.
    tomorrow = (NOW + timedelta(days=1)).isoformat()
    changed = owner.put(path, json=feta_recipe(feta, "50", effective_from=tomorrow))
    assert changed.status_code == 201

    # 2. Only sales from tomorrow on use 50 g.
    assert daily_feta(kitchen) == {
        last_week.date(): Decimal("80"),
        in_two_days.date(): Decimal("50"),
    }


def test_saving_the_same_recipe_again_keeps_the_usage(owner: TestClient, kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.sell("salad", NOW - timedelta(days=1), "3")
    kitchen.db.commit()
    path = f"/api/menu-items/{salad}/recipe"
    owner.put(path, json=feta_recipe(feta, "40"))

    assert owner.put(path, json=feta_recipe(feta, "40")).status_code == 200  # no new version

    assert daily_feta(kitchen) == {(NOW - timedelta(days=1)).date(): Decimal("120")}


def test_mapping_a_dish_after_a_forecast_run_adds_it_to_the_forecast(
    owner: TestClient, kitchen: Kitchen
) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    tomorrow = (NOW + timedelta(days=1)).date()
    run_id = kitchen.forecast_run(NOW.date())
    kitchen.dish_forecast(run_id, "salad", tomorrow, ("12", "20", "28"))
    kitchen.db.commit()
    assert kitchen.ingredient_forecast(run_id) == {}  # the run finished before the recipe

    saved = owner.put(f"/api/menu-items/{salad}/recipe", json=feta_recipe(feta, "40"))

    assert saved.status_code == 201
    kitchen.db.rollback()  # see what the API committed
    assert kitchen.ingredient_forecast(run_id) == {(tomorrow, feta): ("480", "800", "1120")}
