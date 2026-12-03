# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Forecasting data preparation independent of HTTP handling."""

from datetime import date, timedelta
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.forecasting import repository
from app.modules.forecasting.features import TrainingFeatureRow, build_training_features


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
