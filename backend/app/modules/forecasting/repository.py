# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Forecasting data access: imported sales for training, and saved runs and forecasts."""

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

RUNNING = "running"
DONE = "done"
FAILED = "failed"
# kept out of the live forecasts by the promotion gate (issue #164)
REJECTED = "rejected"
MAX_ERROR_LENGTH = 1000


@dataclass(frozen=True)
class DailyDishSales:
    item_id: str
    item_name: str
    business_date: date
    quantity: Decimal
    price: Decimal | None


@dataclass(frozen=True)
class SavedForecast:
    item_id: str
    item_name: str
    business_date: date
    p10: Decimal
    p50: Decimal
    p90: Decimal
    low_confidence: bool


@dataclass(frozen=True)
class SavedRun:
    run_id: UUID
    finished_at: datetime
    training_end: date
    # the run's backtest did not beat seasonal naive (issue #164)
    low_confidence: bool
    forecasts: list[SavedForecast]


class DishForecastValues(Protocol):
    """One dish's forecast for one day, as the model returns it."""

    @property
    def item_id(self) -> str: ...
    @property
    def item_name(self) -> str: ...
    @property
    def business_date(self) -> date: ...
    @property
    def p10(self) -> Decimal: ...
    @property
    def p50(self) -> Decimal: ...
    @property
    def p90(self) -> Decimal: ...
    @property
    def low_confidence(self) -> bool: ...


def training_sales(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    start_date: date,
    end_date: date,
) -> list[DailyDishSales]:
    """Return one row per active dish and confirmed imported day from its first sale onward."""
    rows = db.execute(
        text("""
            WITH coverage AS (
                SELECT DISTINCT dates.business_date::date AS business_date
                FROM sync_jobs AS job
                CROSS JOIN LATERAL generate_series(
                    GREATEST(job.start_date, :start_date)::timestamp,
                    LEAST(job.last_completed_date, :end_date)::timestamp,
                    interval '1 day'
                ) AS dates(business_date)
                WHERE job.restaurant_id = :restaurant_id AND job.provider = :provider
                  AND job.last_completed_date IS NOT NULL
                  AND job.start_date <= :end_date AND job.last_completed_date >= :start_date
            ),
            dish_history AS (
                SELECT item.pos_item_id AS item_id, item.name AS item_name, item.price,
                       min(line.business_date) AS first_sale_date
                FROM menu_items AS item
                JOIN sales_order_lines AS line
                  ON line.restaurant_id = item.restaurant_id
                 AND line.pos_item_id = item.pos_item_id
                JOIN sales_orders AS order_row
                  ON order_row.id = line.sales_order_id
                 AND order_row.restaurant_id = line.restaurant_id
                WHERE item.restaurant_id = :restaurant_id AND item.provider = :provider
                  AND item.is_active AND NOT item.is_mock
                  AND order_row.provider = :provider AND NOT order_row.is_mock
                  AND NOT line.is_voided
                GROUP BY item.pos_item_id, item.name, item.price
            ),
            daily_sales AS (
                SELECT item.pos_item_id AS item_id, item.name AS item_name, item.price,
                       line.business_date, sum(line.quantity) AS quantity
                FROM menu_items AS item
                JOIN sales_order_lines AS line
                  ON line.restaurant_id = item.restaurant_id
                 AND line.pos_item_id = item.pos_item_id
                JOIN sales_orders AS order_row
                  ON order_row.id = line.sales_order_id
                 AND order_row.restaurant_id = line.restaurant_id
                JOIN coverage ON coverage.business_date = line.business_date
                WHERE item.restaurant_id = :restaurant_id AND item.provider = :provider
                  AND item.is_active AND NOT item.is_mock
                  AND order_row.provider = :provider AND NOT order_row.is_mock
                  AND NOT line.is_voided
                GROUP BY item.pos_item_id, item.name, item.price, line.business_date
            )
            SELECT dish.item_id, dish.item_name, coverage.business_date, dish.price,
                   coalesce(daily_sales.quantity, 0) AS quantity
            FROM dish_history AS dish
            JOIN coverage ON coverage.business_date >= dish.first_sale_date
            LEFT JOIN daily_sales
              ON daily_sales.item_id = dish.item_id
             AND daily_sales.business_date = coverage.business_date
            ORDER BY dish.item_id, coverage.business_date
        """),
        {
            "restaurant_id": restaurant_id,
            "provider": provider,
            "start_date": start_date,
            "end_date": end_date,
        },
    )
    return [
        DailyDishSales(
            item_id=row[0],
            item_name=row[1],
            business_date=row[2],
            price=row[3],
            quantity=row[4],
        )
        for row in rows
    ]


def create_run(
    db: Session,
    *,
    restaurant_id: UUID,
    provider: str,
    model_version: str,
    hyperparameters: Mapping[str, int | float | str],
    training_start: date,
    training_end: date,
) -> UUID:
    """Save a running forecast run and return its id. The caller commits."""
    run_id: UUID = db.execute(
        text("""
            INSERT INTO forecast_runs (
                restaurant_id, provider, status, model_version, hyperparameters,
                training_start, training_end
            ) VALUES (
                :restaurant_id, :provider, :status, :model_version,
                CAST(:hyperparameters AS jsonb), :training_start, :training_end
            )
            RETURNING id
        """),
        {
            "restaurant_id": restaurant_id,
            "provider": provider,
            "status": RUNNING,
            "model_version": model_version,
            "hyperparameters": json.dumps(dict(hyperparameters)),
            "training_start": training_start,
            "training_end": training_end,
        },
    ).scalar_one()
    return run_id


def save_forecasts(
    db: Session,
    *,
    restaurant_id: UUID,
    run_id: UUID,
    forecasts: Iterable[DishForecastValues],
) -> int:
    """Save a run's forecasts in one statement and return how many. The caller commits."""
    rows = [
        {
            "pos_item_id": forecast.item_id,
            "item_name": forecast.item_name,
            "business_date": forecast.business_date.isoformat(),
            # strings keep the decimals exact through JSON
            "p10": str(forecast.p10),
            "p50": str(forecast.p50),
            "p90": str(forecast.p90),
            "low_confidence": forecast.low_confidence,
        }
        for forecast in forecasts
    ]
    if rows:
        db.execute(
            text("""
                INSERT INTO dish_forecasts (
                    restaurant_id, forecast_run_id, pos_item_id, item_name, business_date,
                    p10, p50, p90, low_confidence
                )
                SELECT :restaurant_id, :run_id, r.pos_item_id, r.item_name, r.business_date,
                       r.p10, r.p50, r.p90, r.low_confidence
                FROM jsonb_to_recordset(CAST(:rows AS jsonb)) AS r(
                    pos_item_id text, item_name text, business_date date,
                    p10 numeric, p50 numeric, p90 numeric, low_confidence boolean
                )
            """),
            {"restaurant_id": restaurant_id, "run_id": run_id, "rows": json.dumps(rows)},
        )
    return len(rows)


def finish_run(
    db: Session,
    *,
    restaurant_id: UUID,
    run_id: UUID,
    metrics: Mapping[str, object],
    status: str = DONE,
) -> None:
    """Mark a run done (or rejected) with its metrics. The caller commits."""
    db.execute(
        text("""
            UPDATE forecast_runs
            SET status = :status, metrics = CAST(:metrics AS jsonb),
                finished_at = CURRENT_TIMESTAMP
            WHERE id = :run_id AND restaurant_id = :restaurant_id
        """),
        {
            "status": status,
            "metrics": json.dumps(dict(metrics)),
            "run_id": run_id,
            "restaurant_id": restaurant_id,
        },
    )


def fail_run(db: Session, *, restaurant_id: UUID, run_id: UUID, error: str) -> None:
    """Mark a run failed with a short reason. The caller commits."""
    db.execute(
        text("""
            UPDATE forecast_runs
            SET status = :status, error = :error, finished_at = CURRENT_TIMESTAMP
            WHERE id = :run_id AND restaurant_id = :restaurant_id
        """),
        {
            "status": FAILED,
            "error": error[:MAX_ERROR_LENGTH],
            "run_id": run_id,
            "restaurant_id": restaurant_id,
        },
    )


def get_schedule(db: Session, restaurant_id: UUID) -> tuple[str, int] | None:
    row = db.execute(
        text("""
            SELECT frequency, start_day FROM forecast_schedules
            WHERE restaurant_id = :restaurant_id
        """),
        {"restaurant_id": restaurant_id},
    ).first()
    return (row.frequency, row.start_day) if row is not None else None


def save_schedule(db: Session, restaurant_id: UUID, frequency: str, start_day: int) -> None:
    db.execute(
        text("""
            INSERT INTO forecast_schedules (restaurant_id, frequency, start_day)
            VALUES (:restaurant_id, :frequency, :start_day)
            ON CONFLICT (restaurant_id) DO UPDATE
            SET frequency = EXCLUDED.frequency, start_day = EXCLUDED.start_day
        """),
        {"restaurant_id": restaurant_id, "frequency": frequency, "start_day": start_day},
    )


def ensure_schedule(db: Session, restaurant_id: UUID) -> None:
    db.execute(
        text("""
            INSERT INTO forecast_schedules (restaurant_id)
            VALUES (:restaurant_id)
            ON CONFLICT (restaurant_id) DO NOTHING
        """),
        {"restaurant_id": restaurant_id},
    )


def get_schedule_for_update(db: Session, restaurant_id: UUID) -> tuple[str, int, datetime | None]:
    row = db.execute(
        text("""
            SELECT frequency, start_day, last_attempt_at FROM forecast_schedules
            WHERE restaurant_id = :restaurant_id FOR UPDATE
        """),
        {"restaurant_id": restaurant_id},
    ).one()
    return row.frequency, row.start_day, row.last_attempt_at


def mark_attempt(db: Session, restaurant_id: UUID, now: datetime) -> None:
    db.execute(
        text("""
            UPDATE forecast_schedules SET last_attempt_at = :now
            WHERE restaurant_id = :restaurant_id
        """),
        {"restaurant_id": restaurant_id, "now": now},
    )


def latest_run(db: Session, restaurant_id: UUID) -> SavedRun | None:
    """The live run's forecasts (issue #164); without one, the latest done run's."""
    run = db.execute(
        text("""
            SELECT run.id, run.finished_at, run.training_end,
                   NOT coalesce(
                       CAST(run.metrics -> 'backtest' ->> 'beats_seasonal_naive' AS boolean),
                       true
                   )
            FROM forecast_runs AS run
            LEFT JOIN live_forecast_runs AS live ON live.restaurant_id = run.restaurant_id
            WHERE run.restaurant_id = :restaurant_id AND run.status = 'done'
              AND (live.forecast_run_id IS NULL OR live.forecast_run_id = run.id)
            ORDER BY run.created_at DESC, run.id DESC LIMIT 1
        """),
        {"restaurant_id": restaurant_id},
    ).first()
    if run is None:
        return None
    rows = db.execute(
        text("""
            SELECT pos_item_id, item_name, business_date, p10, p50, p90, low_confidence
            FROM dish_forecasts
            WHERE restaurant_id = :restaurant_id AND forecast_run_id = :run_id
            ORDER BY item_name, pos_item_id, business_date
        """),
        {"restaurant_id": restaurant_id, "run_id": run.id},
    )
    return SavedRun(
        run_id=run.id,
        finished_at=run.finished_at,
        training_end=run.training_end,
        low_confidence=run[3],
        forecasts=[SavedForecast(*row) for row in rows],
    )
