# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #184: a dish forecast turned into an ingredient forecast."""

from collections.abc import Iterator
from datetime import UTC, date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.modules.usage.forecast_service import build_ingredient_forecast
from tests.integration.helpers import add_restaurant
from tests.integration.usage_helpers import Kitchen, ModifierLine, Sold

TRAINING_END = date(2026, 12, 9)
DEC_10 = date(2026, 12, 10)
DEC_11 = date(2026, 12, 11)
LONG_AGO = datetime(2024, 1, 1, tzinfo=UTC)
SLOW_LIKELY_BUSY = ("12", "20", "28")
MIAMI = ZoneInfo("America/New_York")


@pytest.fixture
def db(migrated_engine: Engine) -> Iterator[Session]:
    with Session(migrated_engine) as session:
        yield session


@pytest.fixture
def kitchen(db: Session) -> Kitchen:
    return Kitchen(db, add_restaurant(db))


def build(kitchen: Kitchen, run_id: UUID) -> int:
    return build_ingredient_forecast(kitchen.db, restaurant_id=kitchen.restaurant_id, run_id=run_id)


def test_each_quantile_is_plates_times_the_recipe(kitchen: Kitchen) -> None:
    """Slow, likely and busy days of 12, 20 and 28 salads at 40 g feta."""
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    run_id = kitchen.forecast_run(TRAINING_END)
    kitchen.dish_forecast(run_id, "salad", DEC_10, SLOW_LIKELY_BUSY)

    assert build(kitchen, run_id) == 1
    assert kitchen.ingredient_forecast(run_id) == {(DEC_10, feta): ("480", "800", "1120")}


def test_an_ingredients_quantiles_add_up_over_its_dishes(kitchen: Kitchen) -> None:
    salad, gyro = kitchen.dish("salad"), kitchen.dish("gyro")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    kitchen.version(gyro, LONG_AGO, {feta: "15"})
    run_id = kitchen.forecast_run(TRAINING_END)
    kitchen.dish_forecast(run_id, "salad", DEC_10, SLOW_LIKELY_BUSY)
    kitchen.dish_forecast(run_id, "gyro", DEC_10, ("2", "4", "10"))

    build(kitchen, run_id)

    # 480 + 30, 800 + 60, 1120 + 150: both dishes at their slowest, then both at their busiest.
    assert kitchen.ingredient_forecast(run_id) == {(DEC_10, feta): ("510", "860", "1270")}


def test_extras_use_their_average_per_plate_over_the_last_28_days(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    extra_feta = kitchen.modifier("extra-feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"}, (ModifierLine(extra_feta, feta, "add", "30"),))
    # In the 28 days up to Dec 9: 10 salads, 2 with extra feta, so 0.2 x 30 g = +6 g a plate.
    kitchen.sell("salad", datetime(2026, 11, 12, 12, tzinfo=UTC), "8")
    kitchen.sell(
        "salad", datetime(2026, 12, 9, 12, tzinfo=UTC), "2", modifiers=(Sold("extra-feta", "2"),)
    )
    # Before the 28 days: not counted.
    kitchen.sell(
        "salad", datetime(2026, 11, 11, 12, tzinfo=UTC), "5", modifiers=(Sold("extra-feta", "5"),)
    )
    run_id = kitchen.forecast_run(TRAINING_END)
    kitchen.dish_forecast(run_id, "salad", DEC_10, SLOW_LIKELY_BUSY)

    build(kitchen, run_id)

    assert kitchen.ingredient_forecast(run_id) == {(DEC_10, feta): ("552", "920", "1288")}


def test_each_day_uses_the_version_in_effect_that_day(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    kitchen.version(salad, datetime(2026, 12, 11, 15, tzinfo=UTC), {feta: "50"})  # scheduled
    run_id = kitchen.forecast_run(TRAINING_END)
    kitchen.dish_forecast(run_id, "salad", DEC_10, ("1", "1", "1"))
    kitchen.dish_forecast(run_id, "salad", DEC_11, ("1", "1", "1"))

    build(kitchen, run_id)

    assert kitchen.ingredient_forecast(run_id) == {
        (DEC_10, feta): ("40", "40", "40"),
        (DEC_11, feta): ("50", "50", "50"),  # starts that afternoon, so counts all day
    }


def forecast_with_an_evening_change(kitchen: Kitchen, time_zone: str | None) -> UUID:
    """40 g feta, then 50 g from 9 p.m. Miami time on Dec 10 (2 a.m. UTC on Dec 11)."""
    kitchen.db.execute(
        text("UPDATE restaurants SET time_zone = :time_zone WHERE id = :id"),
        {"time_zone": time_zone, "id": kitchen.restaurant_id},
    )
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    kitchen.version(salad, datetime(2026, 12, 10, 21, tzinfo=MIAMI), {feta: "50"})
    run_id = kitchen.forecast_run(TRAINING_END)
    kitchen.dish_forecast(run_id, "salad", DEC_10, ("1", "1", "1"))
    build(kitchen, run_id)
    return run_id


def test_a_day_ends_at_midnight_in_the_restaurants_time_zone(kitchen: Kitchen) -> None:
    run_id = forecast_with_an_evening_change(kitchen, "America/New_York")

    [quantities] = kitchen.ingredient_forecast(run_id).values()
    assert quantities == ("50", "50", "50")  # 9 p.m. is still Dec 10 in Miami


def test_a_restaurant_without_a_time_zone_ends_its_day_at_midnight_utc(kitchen: Kitchen) -> None:
    run_id = forecast_with_an_evening_change(kitchen, None)

    [quantities] = kitchen.ingredient_forecast(run_id).values()
    assert quantities == ("40", "40", "40")  # 2 a.m. UTC is already Dec 11


def test_a_first_version_scheduled_later_also_covers_earlier_days(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, datetime(2026, 12, 20, tzinfo=UTC), {feta: "40"})
    run_id = kitchen.forecast_run(TRAINING_END)
    kitchen.dish_forecast(run_id, "salad", DEC_10, ("1", "2", "3"))

    build(kitchen, run_id)

    assert kitchen.ingredient_forecast(run_id) == {(DEC_10, feta): ("40", "80", "120")}


def test_dishes_without_a_recipe_add_nothing(kitchen: Kitchen) -> None:
    kitchen.dish("soda")
    run_id = kitchen.forecast_run(TRAINING_END)
    kitchen.dish_forecast(run_id, "soda", DEC_10, SLOW_LIKELY_BUSY)

    assert build(kitchen, run_id) == 0
    assert kitchen.ingredient_forecast(run_id) == {}


def test_building_again_replaces_the_runs_forecast(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    run_id = kitchen.forecast_run(TRAINING_END)
    kitchen.dish_forecast(run_id, "salad", DEC_10, SLOW_LIKELY_BUSY)
    build(kitchen, run_id)
    kitchen.version(salad, datetime(2026, 12, 9, tzinfo=UTC), {feta: "50"})

    build(kitchen, run_id)

    assert kitchen.ingredient_forecast(run_id) == {(DEC_10, feta): ("600", "1000", "1400")}


def test_only_the_given_runs_forecast_is_used(kitchen: Kitchen) -> None:
    salad = kitchen.dish("salad")
    feta = kitchen.ingredient("Feta")
    kitchen.version(salad, LONG_AGO, {feta: "40"})
    older, newer = kitchen.forecast_run(TRAINING_END), kitchen.forecast_run(TRAINING_END)
    kitchen.dish_forecast(older, "salad", DEC_10, ("100", "100", "100"))
    kitchen.dish_forecast(newer, "salad", DEC_10, ("1", "1", "1"))

    build(kitchen, newer)

    assert kitchen.ingredient_forecast(older) == {}
    assert kitchen.ingredient_forecast(newer) == {(DEC_10, feta): ("40", "40", "40")}


def test_another_restaurants_run_is_not_built(db: Session, kitchen: Kitchen) -> None:
    other = Kitchen(db, add_restaurant(db, "Other Grill"))
    other_salad = other.dish("salad")
    other.version(other_salad, LONG_AGO, {other.ingredient("Feta"): "40"})
    other_run = other.forecast_run(TRAINING_END)
    other.dish_forecast(other_run, "salad", DEC_10, SLOW_LIKELY_BUSY)

    assert build(kitchen, other_run) == 0
    assert other.ingredient_forecast(other_run) == {}
