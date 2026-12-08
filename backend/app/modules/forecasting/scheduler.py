# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Run restaurant forecasts at most once per 24 hours, on their configured UTC days."""

import logging
import time
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import create_session_factory
from app.core.logging_config import configure_logging, describe_database_error
from app.modules.forecasting.service import run_forecast

logger = logging.getLogger(__name__)
POLL_SECONDS = 60
PROVIDER = "TOAST"


def due(frequency: str, start_day: int, now: datetime, last_attempt: datetime | None) -> bool:
    """Whether a schedule is due at a timezone-aware UTC instant (Monday is day zero)."""
    if now.utcoffset() != timedelta(0):
        raise ValueError("The schedule time must be in UTC.")
    if frequency not in {"daily", "weekly"} or not 0 <= start_day <= 6:
        raise ValueError("Invalid forecast schedule.")
    if last_attempt is not None and now - last_attempt < timedelta(days=1):
        return False
    return frequency == "daily" or now.weekday() == start_day


def _restaurants(db: Session) -> list[UUID]:
    rows = db.execute(
        text("""
            SELECT DISTINCT job.restaurant_id
            FROM sync_jobs AS job
            JOIN restaurants AS restaurant ON restaurant.id = job.restaurant_id
            WHERE restaurant.archived_at IS NULL AND job.provider = :provider
              AND job.last_completed_date IS NOT NULL
            ORDER BY job.restaurant_id
        """),
        {"provider": PROVIDER},
    )
    return list(rows.scalars())


def _claim(db: Session, restaurant_id: UUID, now: datetime) -> bool:
    db.execute(
        text("""
            INSERT INTO forecast_schedules (restaurant_id)
            VALUES (:restaurant_id)
            ON CONFLICT (restaurant_id) DO NOTHING
        """),
        {"restaurant_id": restaurant_id},
    )
    row = db.execute(
        text("""
            SELECT frequency, start_day, last_attempt_at FROM forecast_schedules
            WHERE restaurant_id = :restaurant_id FOR UPDATE
        """),
        {"restaurant_id": restaurant_id},
    ).one()
    if not due(row.frequency, row.start_day, now, row.last_attempt_at):
        db.commit()
        return False
    db.execute(
        text("""
            UPDATE forecast_schedules SET last_attempt_at = :now
            WHERE restaurant_id = :restaurant_id
        """),
        {"restaurant_id": restaurant_id, "now": now},
    )
    db.commit()
    return True


def _training_start(db: Session, restaurant_id: UUID, end: date) -> date:
    first: date | None = db.execute(
        text("""
            SELECT min(start_date) FROM sync_jobs
            WHERE restaurant_id = :restaurant_id AND provider = :provider
              AND last_completed_date IS NOT NULL AND start_date <= :end
        """),
        {"restaurant_id": restaurant_id, "provider": PROVIDER, "end": end},
    ).scalar_one()
    if first is None:
        raise ValueError("No imported sales are available before the forecast date.")
    return first


def run_due(session_factory: sessionmaker[Session], now: datetime | None = None) -> None:
    """Claim each eligible restaurant atomically and record failures without stopping others."""
    with session_factory() as db:
        restaurants = _restaurants(db)
    for restaurant_id in restaurants:
        with session_factory() as db:
            try:
                attempt_time = now or datetime.now(UTC)
                if not _claim(db, restaurant_id, attempt_time):
                    continue
                end = attempt_time.date() - timedelta(days=1)
                run_forecast(
                    db,
                    restaurant_id=restaurant_id,
                    provider=PROVIDER,
                    training_start=_training_start(db, restaurant_id, end),
                    training_end=end,
                )
            except SQLAlchemyError as error:
                db.rollback()
                logger.error(
                    "Scheduled forecast database error for restaurant %s: %s",
                    restaurant_id,
                    describe_database_error(error),
                )
            except ValueError:
                db.rollback()
                logger.exception("Scheduled forecast failed for restaurant %s", restaurant_id)


def main() -> None:
    from app.core.config import get_settings

    settings = get_settings()
    configure_logging(settings.log_level)
    factory = create_session_factory(str(settings.database_url))
    logger.info("Forecast scheduler started; schedules use 00:00 UTC")
    while True:
        try:
            run_due(factory)
        except SQLAlchemyError as error:
            logger.error("Forecast scheduler database error: %s", describe_database_error(error))
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
