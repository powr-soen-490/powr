# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Platform-admin view of restaurant onboarding progress."""

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging_config import describe_database_error
from app.modules.restaurants import onboarding_repository

logger = logging.getLogger(__name__)

OnboardingStep = Literal["toast", "address", "menu", "vendors", "name", "complete"]


class OnboardingProgressStorageError(Exception):
    """The database failed while reading onboarding progress."""


@dataclass(frozen=True)
class OnboardingProgress:
    restaurant_id: UUID
    restaurant_name: str
    created_at: datetime
    current_step: OnboardingStep
    step_started_at: datetime
    duration_is_estimated: bool


def _progress(row: dict[str, Any]) -> OnboardingProgress:
    return OnboardingProgress(
        restaurant_id=row["restaurant_id"],
        restaurant_name=row["restaurant_name"],
        created_at=row["created_at"],
        current_step=row["current_step"],
        step_started_at=row["step_started_at"],
        duration_is_estimated=row["duration_is_estimated"],
    )


def list_progress(db: Session) -> list[OnboardingProgress]:
    try:
        rows = onboarding_repository.list_onboarding_progress(db)
    except SQLAlchemyError as exc:
        logger.error(
            "Database error while listing restaurant onboarding progress (%s)",
            describe_database_error(exc),
        )
        raise OnboardingProgressStorageError from exc
    return [_progress(row) for row in rows]
