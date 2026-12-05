# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #183: db/13_forecasting.sql, migrated up and down.

Each test runs in a throwaway database (see ``scratch_engine``), so nothing here touches a
developer's own data.
"""

import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import IntegrityError

from app.core.database import migrate_down, migrate_up
from tests.integration.helpers import add_restaurant, table_names

FORECAST_TABLES = {"forecast_runs", "dish_forecasts"}
DEC_4 = date(2026, 12, 4)


def add_run(connection: Connection, restaurant_id: uuid.UUID, status: str = "done") -> uuid.UUID:
    statement = text(
        "INSERT INTO forecast_runs (restaurant_id, provider, status, model_version, "
        "hyperparameters, training_start, training_end) VALUES (:restaurant_id, 'TOAST', "
        ":status, 'xgb-quantile-1', '{\"eta\": 0.05}', '2025-12-01', '2026-12-03') RETURNING id"
    )
    run_id: uuid.UUID = connection.execute(
        statement, {"restaurant_id": restaurant_id, "status": status}
    ).scalar_one()
    return run_id


def add_forecast(
    connection: Connection,
    restaurant_id: uuid.UUID,
    run_id: uuid.UUID,
    quantiles: tuple[str, str, str] = ("1.5", "3.25", "6"),
) -> None:
    p10, p50, p90 = (Decimal(value) for value in quantiles)
    connection.execute(
        text(
            "INSERT INTO dish_forecasts (restaurant_id, forecast_run_id, pos_item_id, item_name, "
            "business_date, p10, p50, p90) VALUES (:restaurant_id, :run_id, 'item-gyro', "
            "'Gyro plate', :day, :p10, :p50, :p90)"
        ),
        {
            "restaurant_id": restaurant_id,
            "run_id": run_id,
            "day": DEC_4,
            "p10": p10,
            "p50": p50,
            "p90": p90,
        },
    )


def test_migration_runs_up_and_down_cleanly(scratch_engine: Engine) -> None:
    migrate_up(scratch_engine)
    migrate_up(scratch_engine)  # running it twice changes nothing
    assert table_names(scratch_engine) >= FORECAST_TABLES

    migrate_down(scratch_engine)
    assert table_names(scratch_engine).isdisjoint(FORECAST_TABLES)
    assert "restaurants" in table_names(scratch_engine)

    migrate_up(scratch_engine)
    assert table_names(scratch_engine) >= FORECAST_TABLES


def test_migrating_again_keeps_saved_forecasts(scratch_engine: Engine) -> None:
    migrate_up(scratch_engine)
    with scratch_engine.begin() as connection:
        restaurant_id = add_restaurant(connection)
        add_forecast(connection, restaurant_id, add_run(connection, restaurant_id))

    migrate_up(scratch_engine)

    with scratch_engine.connect() as connection:
        forecasts = connection.execute(text("SELECT count(*) FROM dish_forecasts")).scalar_one()
    assert forecasts == 1


def test_a_run_saves_its_settings_and_metrics(migrated: Connection) -> None:
    run_id = add_run(migrated, add_restaurant(migrated))
    migrated.execute(
        text('UPDATE forecast_runs SET metrics = \'{"wape": "0.21"}\' WHERE id = :id'),
        {"id": run_id},
    )

    saved = migrated.execute(
        text("SELECT hyperparameters, metrics, training_start FROM forecast_runs")
    ).one()
    assert saved.hyperparameters == {"eta": 0.05}
    assert saved.metrics == {"wape": "0.21"}
    assert saved.training_start == date(2025, 12, 1)


def test_a_run_status_must_be_known(migrated: Connection) -> None:
    with pytest.raises(IntegrityError, match="forecast_runs_status_check"):
        add_run(migrated, add_restaurant(migrated), status="paused")


def test_a_training_window_cannot_end_before_it_starts(migrated: Connection) -> None:
    with pytest.raises(IntegrityError, match="forecast_runs_check"):
        migrated.execute(
            text(
                "INSERT INTO forecast_runs (restaurant_id, provider, model_version, "
                "hyperparameters, training_start, training_end) VALUES (:restaurant_id, "
                "'TOAST', 'xgb-quantile-1', '{}', '2026-12-03', '2025-12-01')"
            ),
            {"restaurant_id": add_restaurant(migrated)},
        )


def test_a_forecast_must_belong_to_a_run_of_the_same_restaurant(migrated: Connection) -> None:
    run_id = add_run(migrated, add_restaurant(migrated))
    other_restaurant_id = add_restaurant(migrated, "Other Grill")

    with pytest.raises(IntegrityError, match="dish_forecasts_forecast_run_id_restaurant_id"):
        add_forecast(migrated, other_restaurant_id, run_id)


def test_a_dish_is_forecast_once_per_day_per_run(migrated: Connection) -> None:
    restaurant_id = add_restaurant(migrated)
    run_id = add_run(migrated, restaurant_id)
    add_forecast(migrated, restaurant_id, run_id)
    add_forecast(migrated, restaurant_id, add_run(migrated, restaurant_id))  # a later run

    with pytest.raises(IntegrityError, match="dish_forecasts_forecast_run_id_pos_item_id"):
        add_forecast(migrated, restaurant_id, run_id)


@pytest.mark.parametrize(
    "quantiles",
    [("-1", "2", "3"), ("3", "2", "4"), ("1", "5", "4")],
    ids=["negative", "p10-above-p50", "p50-above-p90"],
)
def test_quantiles_must_be_nonnegative_and_ordered(
    migrated: Connection, quantiles: tuple[str, str, str]
) -> None:
    restaurant_id = add_restaurant(migrated)
    run_id = add_run(migrated, restaurant_id)

    with pytest.raises(IntegrityError, match="ck_dish_forecasts_quantiles"):
        add_forecast(migrated, restaurant_id, run_id, quantiles)


def test_quantities_keep_their_decimals_and_fallback_flag(migrated: Connection) -> None:
    restaurant_id = add_restaurant(migrated)
    add_forecast(migrated, restaurant_id, add_run(migrated, restaurant_id), ("0", "0.35", "1.2"))

    saved = migrated.execute(text("SELECT p10, p50, p90, low_confidence FROM dish_forecasts")).one()
    assert (saved.p10, saved.p50, saved.p90) == (Decimal("0"), Decimal("0.35"), Decimal("1.2"))
    assert saved.low_confidence is False


def test_deleting_a_run_deletes_its_forecasts(migrated: Connection) -> None:
    restaurant_id = add_restaurant(migrated)
    run_id = add_run(migrated, restaurant_id)
    add_forecast(migrated, restaurant_id, run_id)

    migrated.execute(text("DELETE FROM forecast_runs WHERE id = :id"), {"id": run_id})

    assert migrated.execute(text("SELECT count(*) FROM dish_forecasts")).scalar_one() == 0
