# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Model lifecycle on real PostgreSQL (issue #164): the promotion gate, the live run the API
serves, one-command rollback from saved models, and which runs keep their models.

Each test runs in a throwaway database (see ``scratch_engine``) with made-up sales: no real
restaurant data.
"""

from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import migrate_up
from app.modules.forecasting import scheduler
from app.modules.forecasting.lifecycle_service import list_runs
from app.modules.forecasting.model import MODEL_VERSION
from app.modules.forecasting.rollback_service import RollbackError, rollback
from app.modules.forecasting.service import ForecastRunResult, run_forecast
from app.modules.usage import read_repository as usage_read_repository
from tests.integration.helpers import TOAST, add_import_coverage, add_item, add_restaurant, add_sale
from tests.integration.test_forecast_runs import FIRST_DAY, LAST_DAY, add_history
from tests.integration.test_forecast_tables import add_run

ClientFactory = Callable[[], TestClient]
SignUp = Callable[[TestClient, str], dict[str, Any]]
GOOD_ROUNDS = 30
DEGRADED_ROUNDS = 1


def forecast(
    db: Session, restaurant_id: UUID, *, rounds: int, training_end: date = LAST_DAY
) -> ForecastRunResult:
    return run_forecast(
        db,
        restaurant_id=restaurant_id,
        provider=TOAST,
        training_start=FIRST_DAY,
        training_end=training_end,
        num_boost_round=rounds,
        backtest_origins=2,
    )


def count(db: Session, table: str, run_id: UUID) -> int:
    query = text(f"SELECT count(*) FROM {table} WHERE forecast_run_id = :run_id")
    return int(db.execute(query, {"run_id": run_id}).scalar_one())


def test_a_degraded_model_is_rejected_and_the_api_keeps_serving_the_live_run(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    owner = make_client()
    restaurant_id = UUID(sign_up_owner(owner, "owner@example.com")["restaurant_id"])
    with Session(migrated_engine) as db:
        add_history(db, restaurant_id)
        db.commit()

        good = forecast(db, restaurant_id, rounds=GOOD_ROUNDS)
        degraded = forecast(db, restaurant_id, rounds=DEGRADED_ROUNDS)

        assert (good.status, degraded.status) == ("done", "rejected")
        promotion = degraded.metrics["promotion"]
        assert isinstance(promotion, dict)
        assert "worse than the live run" in promotion["reason"]
        assert promotion["live_run_id"] == str(good.run_id)
        # It beats seasonal naive, so only the comparison with the live run stops it.
        live, candidate = Decimal(promotion["live_wape"]), Decimal(promotion["candidate_wape"])
        assert live < candidate < Decimal(promotion["seasonal_naive_wape"])
        assert count(db, "dish_forecasts", degraded.run_id) == 0
        assert count(db, "forecast_models", degraded.run_id) == 0
        assert count(db, "forecast_models", good.run_id) == 2

    response = owner.get("/api/forecast/latest")
    assert response.status_code == 200
    assert response.json()["run_id"] == str(good.run_id)


def test_a_run_that_does_not_beat_seasonal_naive_still_goes_live_marked_low_confidence(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    owner = make_client()
    restaurant_id = UUID(sign_up_owner(owner, "owner@example.com")["restaurant_id"])
    with Session(migrated_engine) as db:
        # The same week again and again: seasonal naive is exact, so nothing can beat it.
        add_import_coverage(db, restaurant_id, FIRST_DAY, LAST_DAY)
        add_item(db, restaurant_id, "gyro")
        for offset in range((LAST_DAY - FIRST_DAY).days + 1):
            add_sale(
                db,
                restaurant_id,
                "gyro",
                FIRST_DAY + timedelta(days=offset),
                Decimal(offset % 7 + 2),
            )
        db.commit()

        first = forecast(db, restaurant_id, rounds=GOOD_ROUNDS)
        again = forecast(db, restaurant_id, rounds=GOOD_ROUNDS)

        for result in (first, again):
            promotion = result.metrics["promotion"]
            assert isinstance(promotion, dict)
            assert (result.status, promotion["low_confidence"]) == ("done", True)
        assert isinstance(first.metrics["promotion"], dict)
        assert first.metrics["promotion"]["reason"].startswith("First run")
        ingredient_run = usage_read_repository.latest_run(db, restaurant_id=restaurant_id)
        assert ingredient_run is not None and ingredient_run.low_confidence is True

    body = owner.get("/api/forecast/latest").json()
    assert (body["run_id"], body["low_confidence"]) == (str(again.run_id), True)


def test_after_a_rejected_schedule_the_scheduler_retrains_with_the_live_settings(
    migrated_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    factory = sessionmaker(bind=migrated_engine)
    with factory() as db:
        restaurant_id = add_restaurant(db)
        add_history(db, restaurant_id)
        db.execute(
            text("INSERT INTO forecast_schedules (restaurant_id, frequency) VALUES (:id, 'daily')"),
            {"id": restaurant_id},
        )
        db.commit()
        live = forecast(
            db, restaurant_id, rounds=GOOD_ROUNDS, training_end=LAST_DAY - timedelta(days=7)
        )

    def degraded_defaults(db: Session, **kwargs: Any) -> ForecastRunResult:
        # The scheduler passes no settings: stand in for worse defaults with one round.
        kwargs.setdefault("num_boost_round", DEGRADED_ROUNDS)
        return run_forecast(db, backtest_origins=2, **kwargs)

    monkeypatch.setattr(scheduler, "run_forecast", degraded_defaults)
    scheduler.run_due(factory, datetime.combine(LAST_DAY + timedelta(days=1), time(), UTC))

    with factory() as db:
        runs = db.execute(
            text("""
                SELECT id, status, training_end, hyperparameters ->> 'num_boost_round' AS rounds
                FROM forecast_runs ORDER BY created_at
            """)
        ).all()
        assert [(run.status, run.rounds) for run in runs] == [
            ("done", str(GOOD_ROUNDS)),
            ("rejected", str(DEGRADED_ROUNDS)),
            ("done", str(GOOD_ROUNDS)),
        ]
        retrained = runs[-1]
        assert retrained.id != live.run_id and retrained.training_end == LAST_DAY
        current = list_runs(db, restaurant_id=restaurant_id)
        assert [run.run_id for run in current if run.is_live] == [retrained.id]


def test_rollback_is_one_call_that_forecasts_again_from_the_saved_models(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    owner = make_client()
    restaurant_id = UUID(sign_up_owner(owner, "owner@example.com")["restaurant_id"])
    with Session(migrated_engine) as db:
        add_history(db, restaurant_id)
        db.commit()
        older = forecast(
            db, restaurant_id, rounds=GOOD_ROUNDS, training_end=LAST_DAY - timedelta(days=7)
        )
        newer = forecast(db, restaurant_id, rounds=GOOD_ROUNDS)
        assert (older.status, newer.status) == ("done", "done")

        restored = rollback(db, restaurant_id=restaurant_id, provider=TOAST, to_run_id=older.run_id)

        assert restored.run_id not in {older.run_id, newer.run_id}
        # Fresh days from the latest imported day, not the older run's own (past) days.
        assert min(row.business_date for row in restored.forecasts) == LAST_DAY + timedelta(days=1)
        saved = db.execute(
            text(
                "SELECT status, hyperparameters, training_end, metrics FROM forecast_runs "
                "WHERE id = :id"
            ),
            {"id": restored.run_id},
        ).one()
        assert saved.status == "done"
        assert saved.hyperparameters["num_boost_round"] == GOOD_ROUNDS
        assert saved.training_end == LAST_DAY
        assert saved.metrics["rollback"] == {
            "restored_run_id": str(older.run_id),
            "replaced_run_id": str(newer.run_id),
            "models": "saved models",
            "models_trained_through": (LAST_DAY - timedelta(days=7)).isoformat(),
            "forecast_rows": len(restored.forecasts),
            "ingredient_forecast_rows": 0,
        }
        assert count(db, "forecast_models", restored.run_id) == 2
        assert count(db, "dish_forecasts", restored.run_id) == len(restored.forecasts)
        ingredient_run = usage_read_repository.latest_run(db, restaurant_id=restaurant_id)
        assert ingredient_run is not None and ingredient_run.id == restored.run_id
        assert [
            run.run_id for run in list_runs(db, restaurant_id=restaurant_id) if run.is_live
        ] == [restored.run_id]

    assert owner.get("/api/forecast/latest").json()["run_id"] == str(restored.run_id)


def test_rollback_refuses_rejected_runs_and_other_restaurants_runs(migrated_engine: Engine) -> None:
    with Session(migrated_engine) as db:
        restaurant_id = add_restaurant(db)
        other_id = add_restaurant(db, "Other Grill")
        add_history(db, restaurant_id)
        add_history(db, other_id)
        db.commit()
        live = forecast(db, restaurant_id, rounds=GOOD_ROUNDS)
        rejected = forecast(db, restaurant_id, rounds=DEGRADED_ROUNDS)
        other = forecast(db, other_id, rounds=GOOD_ROUNDS)

        for run_id, message in (
            (rejected.run_id, "this one is rejected"),
            (other.run_id, "no forecast run with that id"),
        ):
            with pytest.raises(RollbackError, match=message):
                rollback(db, restaurant_id=restaurant_id, provider=TOAST, to_run_id=run_id)

        assert [
            run.run_id for run in list_runs(db, restaurant_id=restaurant_id) if run.is_live
        ] == [live.run_id]


def test_older_runs_lose_their_models_but_still_restore_by_retraining_from_settings(
    migrated_engine: Engine,
) -> None:
    with Session(migrated_engine) as db:
        restaurant_id = add_restaurant(db)
        add_history(db, restaurant_id)
        db.commit()
        runs = [
            forecast(
                db, restaurant_id, rounds=GOOD_ROUNDS, training_end=LAST_DAY - timedelta(days=days)
            )
            for days in (14, 7, 0)
        ]

        # Only the live run and the one before it keep their models; forecasts all stay.
        assert [count(db, "forecast_models", run.run_id) for run in runs] == [0, 2, 2]
        assert count(db, "dish_forecasts", runs[0].run_id) > 0

        restored = rollback(
            db, restaurant_id=restaurant_id, provider=TOAST, to_run_id=runs[0].run_id
        )

        saved = db.execute(
            text(
                "SELECT model_version, hyperparameters, metrics FROM forecast_runs WHERE id = :id"
            ),
            {"id": restored.run_id},
        ).one()
        assert saved.metrics["rollback"]["models"] == "retrained from settings"
        assert saved.metrics["rollback"]["models_trained_through"] == LAST_DAY.isoformat()
        assert saved.hyperparameters["num_boost_round"] == GOOD_ROUNDS
        assert saved.model_version == MODEL_VERSION
        assert min(row.business_date for row in restored.forecasts) == LAST_DAY + timedelta(days=1)
        # The retrained models are saved, so this run can itself be restored instantly.
        assert count(db, "forecast_models", restored.run_id) == 2
        live = [run.run_id for run in list_runs(db, restaurant_id=restaurant_id) if run.is_live]
        assert live == [restored.run_id]


def test_a_run_from_before_models_were_saved_restores_by_retraining(
    migrated_engine: Engine,
) -> None:
    with Session(migrated_engine) as db:
        restaurant_id = add_restaurant(db)
        add_history(db, restaurant_id)
        legacy = db.execute(
            text("""
                INSERT INTO forecast_runs (restaurant_id, provider, status, model_version,
                    hyperparameters, training_start, training_end)
                VALUES (:id, 'TOAST', 'done', 'old', '{"num_boost_round": 5}',
                        :start, '2026-09-01')
                RETURNING id
            """),
            {"id": restaurant_id, "start": FIRST_DAY},
        ).scalar_one()
        db.commit()

        restored = rollback(db, restaurant_id=restaurant_id, provider=TOAST, to_run_id=legacy)

        assert restored.status == "done"
        assert count(db, "forecast_models", restored.run_id) == 2
        rollback_metrics = restored.metrics["rollback"]
        assert isinstance(rollback_metrics, dict)
        assert rollback_metrics["restored_run_id"] == str(legacy)
        assert rollback_metrics["models"] == "retrained from settings"


def test_the_live_run_must_belong_to_the_restaurant_and_models_match_their_confidence(
    migrated: Connection,
) -> None:
    first, second = add_restaurant(migrated), add_restaurant(migrated, "Other Grill")
    second_run = add_run(migrated, second, status="rejected")  # the new status is allowed
    with pytest.raises(IntegrityError, match="live_forecast_runs"), migrated.begin_nested():
        migrated.execute(
            text(
                "INSERT INTO live_forecast_runs (restaurant_id, forecast_run_id) VALUES (:r, :run)"
            ),
            {"r": first, "run": second_run},
        )
    with (
        pytest.raises(IntegrityError, match="ck_forecast_models_boosters"),
        migrated.begin_nested(),
    ):
        migrated.execute(
            text("""
                INSERT INTO forecast_models (restaurant_id, forecast_run_id, pos_item_id,
                    item_name, feature_names, low_confidence, p50)
                VALUES (:r, :run, 'gyro', 'Gyro', '{}', true, '\\x00')
            """),
            {"r": second, "run": second_run},
        )


def test_the_lifecycle_script_can_run_again_without_changing_saved_runs(
    migrated_engine: Engine,
) -> None:
    with Session(migrated_engine) as db:
        restaurant_id = add_restaurant(db)
        add_history(db, restaurant_id)
        db.commit()
        live = forecast(db, restaurant_id, rounds=GOOD_ROUNDS)

    migrate_up(migrated_engine)

    with Session(migrated_engine) as db:
        assert count(db, "forecast_models", live.run_id) == 2
        runs = list_runs(db, restaurant_id=restaurant_id)
        assert [(run.run_id, run.is_live) for run in runs] == [(live.run_id, True)]
