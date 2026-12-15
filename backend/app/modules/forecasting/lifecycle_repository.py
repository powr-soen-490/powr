# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Model lifecycle data access (issue #164): the live run, saved models and run history."""

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.forecasting.model_store import StoredDishModel

# The live run, or, for a restaurant that has never promoted one, its latest done run. The
# forecast page and the ingredient forecast read the same run.
LIVE_RUN_SQL = """
    SELECT run.id, run.status, run.model_version, run.hyperparameters, run.training_start,
           run.training_end, run.metrics
    FROM forecast_runs AS run
    LEFT JOIN live_forecast_runs AS live ON live.restaurant_id = run.restaurant_id
    WHERE run.restaurant_id = :restaurant_id AND run.status = 'done'
      AND (live.forecast_run_id IS NULL OR live.forecast_run_id = run.id)
    ORDER BY run.created_at DESC, run.id DESC
    LIMIT 1
"""


@dataclass(frozen=True)
class RunRecord:
    run_id: UUID
    status: str
    model_version: str
    hyperparameters: dict[str, Any]
    training_start: date
    training_end: date
    metrics: dict[str, Any]


@dataclass(frozen=True)
class RunSummary:
    run_id: UUID
    created_at: datetime
    status: str
    model_wape: str | None
    seasonal_naive_wape: str | None
    is_live: bool
    has_models: bool


def live_run(db: Session, restaurant_id: UUID) -> RunRecord | None:
    row = db.execute(text(LIVE_RUN_SQL), {"restaurant_id": restaurant_id}).first()
    return None if row is None else RunRecord(*row)


def get_run(db: Session, *, restaurant_id: UUID, run_id: UUID) -> RunRecord | None:
    row = db.execute(
        text("""
            SELECT id, status, model_version, hyperparameters, training_start, training_end,
                   metrics
            FROM forecast_runs WHERE id = :run_id AND restaurant_id = :restaurant_id
        """),
        {"restaurant_id": restaurant_id, "run_id": run_id},
    ).first()
    return None if row is None else RunRecord(*row)


def set_live(db: Session, *, restaurant_id: UUID, run_id: UUID) -> None:
    """Point the restaurant's forecasts at a run of the same restaurant. The caller commits."""
    db.execute(
        text("""
            INSERT INTO live_forecast_runs (restaurant_id, forecast_run_id)
            VALUES (:restaurant_id, :run_id)
            ON CONFLICT (restaurant_id) DO UPDATE
            SET forecast_run_id = EXCLUDED.forecast_run_id, promoted_at = CURRENT_TIMESTAMP
        """),
        {"restaurant_id": restaurant_id, "run_id": run_id},
    )


def save_models(
    db: Session, *, restaurant_id: UUID, run_id: UUID, models: Iterable[StoredDishModel]
) -> int:
    """Save a run's dish models and return how many. The caller commits."""
    rows = [
        {
            "restaurant_id": restaurant_id,
            "run_id": run_id,
            "item_id": model.item_id,
            "item_name": model.item_name,
            "feature_names": list(model.feature_names),
            "low_confidence": model.low_confidence,
            "p10": model.p10,
            "p50": model.p50,
            "p90": model.p90,
        }
        for model in models
    ]
    if rows:
        db.execute(
            text("""
                INSERT INTO forecast_models (
                    restaurant_id, forecast_run_id, pos_item_id, item_name, feature_names,
                    low_confidence, p10, p50, p90
                ) VALUES (
                    :restaurant_id, :run_id, :item_id, :item_name, :feature_names,
                    :low_confidence, :p10, :p50, :p90
                )
            """),
            rows,
        )
    return len(rows)


def load_models(db: Session, *, restaurant_id: UUID, run_id: UUID) -> list[StoredDishModel]:
    rows = db.execute(
        text("""
            SELECT pos_item_id, item_name, feature_names, low_confidence, p10, p50, p90
            FROM forecast_models
            WHERE restaurant_id = :restaurant_id AND forecast_run_id = :run_id
            ORDER BY pos_item_id
        """),
        {"restaurant_id": restaurant_id, "run_id": run_id},
    )
    return [
        StoredDishModel(
            item_id=row.pos_item_id,
            item_name=row.item_name,
            feature_names=tuple(row.feature_names),
            low_confidence=row.low_confidence,
            p10=_bytes(row.p10),
            p50=_bytes(row.p50),
            p90=_bytes(row.p90),
        )
        for row in rows
    ]


def copy_models(db: Session, *, restaurant_id: UUID, from_run: UUID, to_run: UUID) -> int:
    """Give a rollback run the models it reuses. The caller commits."""
    result = db.execute(
        text("""
            INSERT INTO forecast_models (
                restaurant_id, forecast_run_id, pos_item_id, item_name, feature_names,
                low_confidence, p10, p50, p90
            )
            SELECT restaurant_id, :to_run, pos_item_id, item_name, feature_names,
                   low_confidence, p10, p50, p90
            FROM forecast_models
            WHERE restaurant_id = :restaurant_id AND forecast_run_id = :from_run
        """),
        {"restaurant_id": restaurant_id, "from_run": from_run, "to_run": to_run},
    )
    return int(result.rowcount)  # type: ignore[attr-defined]


def prune_models(db: Session, *, restaurant_id: UUID, keep_runs: int) -> int:
    """Keep the models of keep_runs runs: the live one, then the latest other done runs that
    have any. Delete the rest; forecasts and metrics stay. The live run counts even while it
    is still being finished. The caller commits."""
    result = db.execute(
        text("""
            DELETE FROM forecast_models
            WHERE restaurant_id = :restaurant_id
              AND forecast_run_id NOT IN (
                  SELECT run.id
                  FROM forecast_runs AS run
                  LEFT JOIN live_forecast_runs AS live
                    ON live.restaurant_id = run.restaurant_id
                  WHERE run.restaurant_id = :restaurant_id
                    AND (run.status = 'done' OR run.id = live.forecast_run_id)
                    AND EXISTS (
                        SELECT 1 FROM forecast_models AS saved
                        WHERE saved.forecast_run_id = run.id
                    )
                  ORDER BY run.id = live.forecast_run_id DESC NULLS LAST,
                           run.created_at DESC, run.id DESC
                  LIMIT :keep_runs
              )
        """),
        {"restaurant_id": restaurant_id, "keep_runs": keep_runs},
    )
    return int(result.rowcount)  # type: ignore[attr-defined]


def add_metrics(
    db: Session, *, restaurant_id: UUID, run_id: UUID, metrics: Mapping[str, object]
) -> None:
    """Merge keys into a run's metrics. The caller commits."""
    db.execute(
        text("""
            UPDATE forecast_runs SET metrics = metrics || CAST(:metrics AS jsonb)
            WHERE id = :run_id AND restaurant_id = :restaurant_id
        """),
        {"restaurant_id": restaurant_id, "run_id": run_id, "metrics": json.dumps(dict(metrics))},
    )


def list_runs(db: Session, *, restaurant_id: UUID, limit: int) -> list[RunSummary]:
    rows = db.execute(
        text(
            """
            SELECT run.id, run.created_at, run.status,
                   run.metrics -> 'model' ->> 'wape',
                   run.metrics -> 'seasonal_naive' ->> 'wape',
                   run.id = live.id,
                   EXISTS (SELECT 1 FROM forecast_models AS saved
                           WHERE saved.forecast_run_id = run.id)
            FROM forecast_runs AS run
            LEFT JOIN ("""
            + LIVE_RUN_SQL
            + """) AS live ON true
            WHERE run.restaurant_id = :restaurant_id
            ORDER BY run.created_at DESC, run.id DESC
            LIMIT :limit
        """
        ),
        {"restaurant_id": restaurant_id, "limit": limit},
    )
    return [
        RunSummary(
            run_id=row[0],
            created_at=row[1],
            status=row[2],
            model_wape=row[3],
            seasonal_naive_wape=row[4],
            is_live=bool(row[5]),
            has_models=row[6],
        )
        for row in rows
    ]


def _bytes(value: bytes | memoryview | None) -> bytes | None:
    return None if value is None else bytes(value)
