# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Forecasting data preparation, backtests and saved forecast runs, independent of HTTP."""

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.forecasting import lifecycle_service, repository
from app.modules.forecasting.backtest import DEFAULT_ORIGINS, BacktestResult, run_backtest
from app.modules.forecasting.features import (
    FEATURE_HISTORY_DAYS,
    TrainingFeatureRow,
    build_training_features,
)
from app.modules.forecasting.holiday_effects import HOLIDAY_HISTORY_DAYS
from app.modules.forecasting.model import (
    DEFAULT_NUM_BOOST_ROUND,
    DEFAULT_XGBOOST_PARAMETERS,
    MODEL_VERSION,
    DailyQuantileForecast,
    DishQuantileModel,
    forecast_dishes,
    train_and_forecast,
    train_dish_models,
)
from app.modules.usage import forecast_service as usage_forecast_service

logger = logging.getLogger(__name__)

# Sales loaded before a training window: lag features and past holidays' effects need them.
HISTORY_BEFORE_TRAINING_DAYS = max(FEATURE_HISTORY_DAYS, HOLIDAY_HISTORY_DAYS)

type Parameters = Mapping[str, int | float | str]


@dataclass(frozen=True)
class ForecastRunResult:
    run_id: UUID
    metrics: dict[str, object]
    forecasts: list[DailyQuantileForecast]
    # done when the run went live, rejected when the promotion gate kept the live run
    status: str


def get_training_data(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    start_date: date,
    end_date: date,
) -> list[repository.DailyDishSales]:
    """Load item/day quantities from imported sales for the inclusive date window."""
    if start_date > end_date:
        raise ValueError("The start date must be on or before the end date.")
    return repository.training_sales(
        db,
        restaurant_id=restaurant_id,
        provider=provider,
        start_date=start_date,
        end_date=end_date,
    )


def get_training_features(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    start_date: date,
    end_date: date,
) -> list[TrainingFeatureRow]:
    """Load leakage-safe model features for the inclusive target-date range."""
    if start_date > end_date:
        raise ValueError("The start date must be on or before the end date.")
    history_start = start_date - timedelta(days=28)
    history = repository.training_sales(
        db,
        restaurant_id=restaurant_id,
        provider=provider,
        start_date=history_start,
        end_date=end_date,
    )
    return [
        row
        for row in build_training_features(history)
        if start_date <= row.business_date <= end_date
    ]


def train_models(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    start_date: date,
    end_date: date,
    parameters: Mapping[str, int | float | str] | None = None,
    num_boost_round: int = DEFAULT_NUM_BOOST_ROUND,
) -> dict[str, DishQuantileModel]:
    """Train one packaged P10/P50/P90 XGBoost model for each dish in the date window."""
    rows = get_training_features(
        db,
        restaurant_id=restaurant_id,
        provider=provider,
        start_date=start_date,
        end_date=end_date,
    )
    return train_dish_models(rows, parameters=parameters, num_boost_round=num_boost_round)


def forecast_models(
    models: Mapping[str, DishQuantileModel],
    history: list[repository.DailyDishSales],
) -> list[DailyQuantileForecast]:
    """Return each model's 14-day P10/P50/P90 forecast from supplied imported history."""
    return forecast_dishes(models, history)


def backtest_models(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    start_date: date,
    end_date: date,
    training_days: int | None = None,
    origins: int = DEFAULT_ORIGINS,
    parameters: Mapping[str, int | float | str] | None = None,
    num_boost_round: int = DEFAULT_NUM_BOOST_ROUND,
) -> BacktestResult:
    """Run the rolling-origin backtest on imported sales from start_date to end_date.

    The last origin's 14-day horizon ends on the last imported day in the window.
    """
    if start_date > end_date:
        raise ValueError("The start date must be on or before the end date.")
    history = repository.training_sales(
        db,
        restaurant_id=restaurant_id,
        provider=provider,
        start_date=start_date - timedelta(days=HISTORY_BEFORE_TRAINING_DAYS),
        end_date=end_date,
    )
    return run_backtest(
        history,
        training_start=start_date,
        training_days=training_days,
        origins=origins,
        parameters=parameters,
        num_boost_round=num_boost_round,
    )


def run_forecast(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    training_start: date,
    training_end: date,
    parameters: Parameters | None = None,
    num_boost_round: int = DEFAULT_NUM_BOOST_ROUND,
    backtest_origins: int = DEFAULT_ORIGINS,
) -> ForecastRunResult:
    """Backtest, train on [training_start, training_end] and save the next 14 days' forecasts.

    The run is committed as running first, so a failure is still recorded, as failed with its
    reason. The backtest then goes through the promotion gate (issue #164): a run with the
    same settings as the live run always goes live (marked low confidence if it does not beat
    seasonal naive); a run with changed settings that scores worse than the live settings on
    the same days is saved as rejected with its metrics, and the live run keeps serving. A
    promoted run's dish
    forecasts, the ingredient forecast built from them, its models, the live-run pointer and
    the finished run are committed together.
    """
    if training_start > training_end:
        raise ValueError("The training start must be on or before the training end.")
    hyperparameters: dict[str, int | float | str] = {
        **DEFAULT_XGBOOST_PARAMETERS,
        **(parameters or {}),
        "num_boost_round": num_boost_round,
    }
    run_id = repository.create_run(
        db,
        restaurant_id=restaurant_id,
        provider=provider,
        model_version=MODEL_VERSION,
        hyperparameters=hyperparameters,
        training_start=training_start,
        training_end=training_end,
    )
    db.commit()
    logger.info(
        "Forecast run %s started for restaurant %s: training %s to %s",
        run_id,
        restaurant_id,
        training_start,
        training_end,
    )
    try:
        result = _train_and_save(
            db,
            run_id=run_id,
            restaurant_id=restaurant_id,
            provider=provider,
            training_start=training_start,
            training_end=training_end,
            parameters=parameters,
            hyperparameters=hyperparameters,
            num_boost_round=num_boost_round,
            backtest_origins=backtest_origins,
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        repository.fail_run(
            db, restaurant_id=restaurant_id, run_id=run_id, error=f"{type(exc).__name__}: {exc}"
        )
        db.commit()
        logger.exception("Forecast run %s failed", run_id)
        raise
    if result.status == repository.REJECTED:
        promotion = result.metrics["promotion"]
        reason = promotion["reason"] if isinstance(promotion, dict) else ""
        logger.warning("Forecast run %s was not promoted: %s", run_id, reason)
    else:
        logger.info("Forecast run %s went live with %d forecasts", run_id, len(result.forecasts))
    return result


def _train_and_save(
    db: Session,
    *,
    run_id: UUID,
    restaurant_id: UUID,
    provider: str,
    training_start: date,
    training_end: date,
    parameters: Parameters | None,
    hyperparameters: Mapping[str, int | float | str],
    num_boost_round: int,
    backtest_origins: int,
) -> ForecastRunResult:
    history = repository.training_sales(
        db,
        restaurant_id=restaurant_id,
        provider=provider,
        start_date=training_start - timedelta(days=HISTORY_BEFORE_TRAINING_DAYS),
        end_date=training_end,
    )
    if not history:
        raise ValueError("No imported sales were found in the training window.")
    last_day = max(row.business_date for row in history)
    if last_day < training_end:
        raise ValueError(
            f"Imported sales end on {last_day.isoformat()}, before the training end "
            f"{training_end.isoformat()}."
        )

    backtest = run_backtest(
        history,
        training_start=training_start,
        origins=backtest_origins,
        parameters=parameters,
        num_boost_round=num_boost_round,
    )
    decision = lifecycle_service.gate(
        db,
        restaurant_id=restaurant_id,
        history=history,
        training_start=training_start,
        origins=backtest_origins,
        hyperparameters=hyperparameters,
        backtest=backtest,
    )
    if not decision.promote:
        # The final model is not trained: the live run's forecasts stay, so it would not be used.
        rejected: dict[str, object] = {**backtest.as_metrics(), "promotion": decision.as_json()}
        repository.finish_run(
            db,
            restaurant_id=restaurant_id,
            run_id=run_id,
            metrics=rejected,
            status=repository.REJECTED,
        )
        return ForecastRunResult(run_id, rejected, [], repository.REJECTED)
    trained = train_and_forecast(
        history,
        build_training_features(history),
        training_start=training_start,
        origin=training_end + timedelta(days=1),
        parameters=parameters,
        num_boost_round=num_boost_round,
    )
    saved = repository.save_forecasts(
        db, restaurant_id=restaurant_id, run_id=run_id, forecasts=trained.forecasts
    )
    ingredient_rows = usage_forecast_service.build_ingredient_forecast(
        db, restaurant_id=restaurant_id, run_id=run_id
    )
    saved_models = lifecycle_service.promote(
        db, restaurant_id=restaurant_id, run_id=run_id, models=trained.models
    )
    metrics: dict[str, object] = {
        **backtest.as_metrics(),
        "promotion": decision.as_json(),
        "training": {
            "items": len(trained.models),
            "low_confidence_items": trained.low_confidence_items,
            "forecast_rows": saved,
            "ingredient_forecast_rows": ingredient_rows,
            "saved_models": saved_models,
            "holiday_effects": {
                event: str(effect) for event, effect in sorted(trained.holiday_effects.items())
            },
        },
    }
    repository.finish_run(db, restaurant_id=restaurant_id, run_id=run_id, metrics=metrics)
    return ForecastRunResult(run_id, metrics, trained.forecasts, repository.DONE)
