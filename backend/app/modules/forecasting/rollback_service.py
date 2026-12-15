# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Roll a restaurant's forecasts back to an earlier promoted run (issue #164).

Pointing back at the old run alone would show forecasts whose 14 days may already be over.
So a rollback forecasts again from the latest imported day, with no redeploy:

- from the old run's saved models when it still has them (the live run and the one before
  it), in seconds and without retraining;
- otherwise (models deleted, or trained by older code whose features have changed) by
  retraining with the old run's saved settings on all imported sales, which takes minutes but
  lets any run that went live be restored.

The result is saved as a new done run with the old run's settings, and it becomes the live run.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.forecasting import (
    lifecycle_repository,
    lifecycle_service,
    model_store,
    repository,
)
from app.modules.forecasting.features import build_training_features
from app.modules.forecasting.lifecycle_repository import RunRecord
from app.modules.forecasting.model import (
    MODEL_VERSION,
    TrainedForecast,
    forecast_from_models,
    train_and_forecast,
)
from app.modules.forecasting.repository import DailyDishSales
from app.modules.forecasting.service import HISTORY_BEFORE_TRAINING_DAYS, ForecastRunResult
from app.modules.pos import import_service
from app.modules.usage import forecast_service as usage_forecast_service


class RollbackError(ValueError):
    """The rollback cannot be done; the message says why."""


@dataclass(frozen=True)
class _Restored:
    forecast: TrainedForecast
    model_version: str
    models_trained_through: date
    retrained: bool


def rollback(
    db: Session, *, restaurant_id: UUID, provider: str, to_run_id: UUID
) -> ForecastRunResult:
    """Make a fresh forecast from to_run_id's models (or its settings, retrained when its
    models were deleted) the live one, and commit it."""
    source = lifecycle_repository.get_run(db, restaurant_id=restaurant_id, run_id=to_run_id)
    if source is None:
        raise RollbackError("This restaurant has no forecast run with that id.")
    if source.status != repository.DONE:
        raise RollbackError(
            f"Only a run that went live can be restored; this one is {source.status}."
        )
    bounds = import_service.get_training_bounds(db, restaurant_id=restaurant_id)
    if bounds is None:
        raise RollbackError("No imported sales are available to forecast from.")
    last_day = bounds[1]
    origin = last_day + timedelta(days=1)
    history = repository.training_sales(
        db,
        restaurant_id=restaurant_id,
        provider=provider,
        start_date=min(source.training_start, origin)
        - timedelta(days=HISTORY_BEFORE_TRAINING_DAYS),
        end_date=last_day,
    )
    # Saved models only fit the features of the code that trained them.
    stored = (
        lifecycle_repository.load_models(db, restaurant_id=restaurant_id, run_id=to_run_id)
        if source.model_version == MODEL_VERSION
        else []
    )
    if stored:
        models = {saved.item_id: model_store.load(saved) for saved in stored}
        restored = _Restored(
            forecast_from_models(models, history, origin=origin),
            source.model_version,
            source.training_end,
            retrained=False,
        )
    else:
        restored = _retrain(source, history, last_day)
    if not restored.forecast.forecasts:
        raise RollbackError("None of the run's dishes sold in the weeks before the forecast.")
    result = _save_rollback_run(
        db, restaurant_id=restaurant_id, provider=provider, source=source, restored=restored
    )
    db.commit()
    return result


def _retrain(source: RunRecord, history: list[DailyDishSales], last_day: date) -> _Restored:
    """Train with the source run's settings on its training start up to last_day.

    Uses the current code: a run from an older MODEL_VERSION gets its settings back, not its
    old features, as that code is no longer deployed.
    """
    trained = train_and_forecast(
        history,
        build_training_features(history),
        training_start=source.training_start,
        origin=last_day + timedelta(days=1),
        parameters=lifecycle_service.settings_parameters(source.hyperparameters),
        num_boost_round=lifecycle_service.settings_rounds(source.hyperparameters),
    )
    return _Restored(trained, MODEL_VERSION, last_day, retrained=True)


def _save_rollback_run(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    source: RunRecord,
    restored: _Restored,
) -> ForecastRunResult:
    """Save the rollback as a new run with the source's settings, and make it live.

    Its training window ends on the day before its forecasts start; when the source's saved
    models were reused, they were trained up to the source's training end, kept in the metrics.
    """
    forecast = restored.forecast
    last_day = min(row.business_date for row in forecast.forecasts) - timedelta(days=1)
    previous = lifecycle_repository.live_run(db, restaurant_id)
    run_id = repository.create_run(
        db,
        restaurant_id=restaurant_id,
        provider=provider,
        model_version=restored.model_version,
        hyperparameters=source.hyperparameters,
        training_start=source.training_start,
        training_end=last_day,
    )
    saved = repository.save_forecasts(
        db, restaurant_id=restaurant_id, run_id=run_id, forecasts=forecast.forecasts
    )
    if restored.retrained:
        lifecycle_repository.save_models(
            db,
            restaurant_id=restaurant_id,
            run_id=run_id,
            models=[model_store.dump(model) for model in forecast.models.values()],
        )
    else:
        lifecycle_repository.copy_models(
            db, restaurant_id=restaurant_id, from_run=source.run_id, to_run=run_id
        )
    ingredient_rows = usage_forecast_service.build_ingredient_forecast(
        db, restaurant_id=restaurant_id, run_id=run_id
    )
    metrics: dict[str, object] = {
        key: value for key, value in source.metrics.items() if key != "training"
    }
    metrics["rollback"] = {
        "restored_run_id": str(source.run_id),
        "replaced_run_id": None if previous is None else str(previous.run_id),
        "models": "retrained from settings" if restored.retrained else "saved models",
        "models_trained_through": restored.models_trained_through.isoformat(),
        "forecast_rows": saved,
        "ingredient_forecast_rows": ingredient_rows,
    }
    repository.finish_run(db, restaurant_id=restaurant_id, run_id=run_id, metrics=metrics)
    lifecycle_repository.set_live(db, restaurant_id=restaurant_id, run_id=run_id)
    lifecycle_repository.prune_models(
        db, restaurant_id=restaurant_id, keep_runs=lifecycle_service.KEEP_MODEL_RUNS
    )
    return ForecastRunResult(run_id, metrics, forecast.forecasts, repository.DONE)
