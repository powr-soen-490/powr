# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Forecasting data preparation independent of HTTP handling."""

from datetime import date
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.forecasting import repository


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
