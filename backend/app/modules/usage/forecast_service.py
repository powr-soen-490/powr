# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Turns a forecast run's dish forecast into a 14-day ingredient forecast with a low,
expected and high band (P10, P50, P90). The rules are in ``forecast_repository``."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.usage import forecast_repository


def build_ingredient_forecast(db: Session, *, restaurant_id: UUID, run_id: UUID) -> int:
    """Work out the run's ingredient forecast again, replacing any saved one. Returns the
    number of ingredient-day rows saved. Does not commit, so it can be saved together with
    the run."""
    forecast_repository.delete_forecast(db, restaurant_id=restaurant_id, run_id=run_id)
    return forecast_repository.insert_forecast(db, restaurant_id=restaurant_id, run_id=run_id)
