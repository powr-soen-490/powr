# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Run restaurant forecasts at most once per 24 hours, on their configured UTC days."""

import logging
import time
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import create_session_factory
from app.core.logging_config import configure_logging, describe_database_error
from app.modules.forecasting import lifecycle_service, repository
from app.modules.forecasting.service import run_forecast
from app.modules.pos import import_service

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
    return import_service.list_restaurants_with_completed_imports(db)


def _claim(db: Session, restaurant_id: UUID, now: datetime) -> bool:
    repository.ensure_schedule(db, restaurant_id)
    frequency, start_day, last_attempt = repository.get_schedule_for_update(db, restaurant_id)
    if not due(frequency, start_day, now, last_attempt):
        db.commit()
        return False
    repository.mark_attempt(db, restaurant_id, now)
    db.commit()
    return True


def _forecast(db: Session, restaurant_id: UUID, training_start: date, training_end: date) -> None:
    """Run the forecast with the current settings. If the promotion gate rejects them, retrain
    straight away with the live run's settings (issue #164): that run always goes live, so the
    restaurant's forecast still covers the next 14 days and the latest sales."""
    result = run_forecast(
        db,
        restaurant_id=restaurant_id,
        provider=PROVIDER,
        training_start=training_start,
        training_end=training_end,
    )
    if result.status != repository.REJECTED:
        return
    live = lifecycle_service.live_run(db, restaurant_id)
    if live is None:
        return
    logger.info("Retraining restaurant %s with the live run's settings", restaurant_id)
    run_forecast(
        db,
        restaurant_id=restaurant_id,
        provider=PROVIDER,
        training_start=training_start,
        training_end=training_end,
        parameters=lifecycle_service.settings_parameters(live.hyperparameters),
        num_boost_round=lifecycle_service.settings_rounds(live.hyperparameters),
    )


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
                bounds = import_service.get_training_bounds(db, restaurant_id=restaurant_id)
                if bounds is None:
                    raise ValueError("No imported sales are available.")
                training_start, training_end = bounds
                _forecast(db, restaurant_id, training_start, training_end)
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
            except Exception:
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
