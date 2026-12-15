# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Read the latest completed forecast run for one restaurant."""

import logging
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging_config import describe_database_error
from app.modules.forecasting import repository
from app.modules.forecasting.features import holiday_event, is_holiday

logger = logging.getLogger(__name__)


class ForecastStorageError(Exception):
    """The latest forecast could not be read."""


@dataclass(frozen=True)
class ForecastPoint:
    item_id: str
    item_name: str
    business_date: date
    p10: Decimal
    p50: Decimal
    p90: Decimal
    low_confidence: bool
    holiday: str | None


@dataclass(frozen=True)
class LatestForecast:
    run_id: UUID
    finished_at: datetime
    training_end: date
    forecasts: list[ForecastPoint]
    # the run did not beat seasonal naive in its backtest (issue #164)
    low_confidence: bool


def latest_run(db: Session, restaurant_id: UUID) -> LatestForecast | None:
    try:
        run = repository.latest_run(db, restaurant_id)
    except SQLAlchemyError as error:
        logger.error("Could not read forecasts: %s", describe_database_error(error))
        raise ForecastStorageError from error
    if run is None:
        return None
    points = [
        ForecastPoint(
            item_id=row.item_id,
            item_name=row.item_name,
            business_date=row.business_date,
            p10=row.p10,
            p50=row.p50,
            p90=row.p90,
            low_confidence=row.low_confidence,
            holiday=holiday_event(row.business_date)
            or ("holiday" if is_holiday(row.business_date) else None),
        )
        for row in run.forecasts
    ]
    return LatestForecast(run.run_id, run.finished_at, run.training_end, points, run.low_confidence)
