# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Model lifecycle (issue #164): gate a new run, then promote it and keep its models.

The live run is the one whose forecasts the forecast page and the ingredient forecast show.
A run replaces it only through the gate in ``promotion``; a promoted run's models are saved
so a rollback can forecast again from them without retraining or redeploying.
"""

from collections.abc import Mapping
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.forecasting import lifecycle_repository, model_store
from app.modules.forecasting.backtest import BacktestResult, run_backtest
from app.modules.forecasting.lifecycle_repository import RunRecord, RunSummary
from app.modules.forecasting.model import DEFAULT_NUM_BOOST_ROUND, DishQuantileModel
from app.modules.forecasting.promotion import GateDecision, Scores, decide
from app.modules.forecasting.repository import DailyDishSales

# Models are kept for the live run and the run before it, so the last promotion can be
# undone. A dish's three boosters take about 270 KB compressed.
KEEP_MODEL_RUNS = 2

type Hyperparameters = Mapping[str, int | float | str]


def gate(
    db: Session,
    *,
    restaurant_id: UUID,
    history: list[DailyDishSales],
    training_start: date,
    origins: int,
    hyperparameters: Hyperparameters,
    backtest: BacktestResult,
) -> GateDecision:
    """Decide whether a run with this backtest may go live (see ``promotion.decide``).

    The live settings are backtested again on the same origins only when this run's settings
    differ from the live run's: with the same settings the scores would be identical, as the
    backtest is seeded and single-threaded per booster.
    """
    live = lifecycle_repository.live_run(db, restaurant_id)
    live_scores = None
    if live is not None and live.hyperparameters != dict(hyperparameters):
        live_scores = _scores(
            run_backtest(
                history,
                training_start=training_start,
                origins=origins,
                parameters=settings_parameters(live.hyperparameters),
                num_boost_round=settings_rounds(live.hyperparameters),
            )
        )
    return decide(
        candidate=_scores(backtest),
        seasonal_naive_wape=backtest.seasonal_naive.wape,
        live=live_scores,
        live_run_id=None if live is None else live.run_id,
    )


def settings_parameters(hyperparameters: Mapping[str, Any]) -> dict[str, int | float | str]:
    """The XGBoost parameters of saved run settings, without the boost-round count."""
    return {key: value for key, value in hyperparameters.items() if key != "num_boost_round"}


def settings_rounds(hyperparameters: Mapping[str, Any]) -> int:
    return int(hyperparameters.get("num_boost_round", DEFAULT_NUM_BOOST_ROUND))


def promote(
    db: Session,
    *,
    restaurant_id: UUID,
    run_id: UUID,
    models: Mapping[str, DishQuantileModel],
) -> int:
    """Save a run's models, make it the live run and prune older models. Returns the number
    of models saved. The caller commits."""
    saved = lifecycle_repository.save_models(
        db,
        restaurant_id=restaurant_id,
        run_id=run_id,
        models=[model_store.dump(model) for model in models.values()],
    )
    lifecycle_repository.set_live(db, restaurant_id=restaurant_id, run_id=run_id)
    lifecycle_repository.prune_models(db, restaurant_id=restaurant_id, keep_runs=KEEP_MODEL_RUNS)
    return saved


def live_run(db: Session, restaurant_id: UUID) -> RunRecord | None:
    return lifecycle_repository.live_run(db, restaurant_id)


def list_runs(db: Session, *, restaurant_id: UUID, limit: int = 10) -> list[RunSummary]:
    return lifecycle_repository.list_runs(db, restaurant_id=restaurant_id, limit=limit)


def _scores(backtest: BacktestResult) -> Scores:
    return Scores(wape=backtest.model.wape, p90_coverage=backtest.model.p90_coverage)
