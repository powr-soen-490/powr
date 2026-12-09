# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Read and update the current restaurant's forecast schedule."""

import logging
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging_config import describe_database_error
from app.modules.forecasting import repository

logger = logging.getLogger(__name__)


class ScheduleStorageError(Exception):
    """The schedule could not be read or saved."""


def get_schedule(db: Session, restaurant_id: UUID) -> tuple[str, int]:
    try:
        return repository.get_schedule(db, restaurant_id) or ("weekly", 0)
    except SQLAlchemyError as error:
        logger.error("Could not read forecast schedule: %s", describe_database_error(error))
        raise ScheduleStorageError from error


def save_schedule(db: Session, restaurant_id: UUID, frequency: str, start_day: int) -> None:
    if frequency not in {"daily", "weekly"} or not 0 <= start_day <= 6:
        raise ValueError("Invalid forecast schedule.")
    try:
        repository.save_schedule(db, restaurant_id, frequency, start_day)
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        logger.error("Could not save forecast schedule: %s", describe_database_error(error))
        raise ScheduleStorageError from error
