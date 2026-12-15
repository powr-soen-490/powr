# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Turns a forecast run's dish forecast into a 14-day ingredient forecast with a low,
expected and high band (P10, P50, P90). The rules are in ``forecast_repository``."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.usage import forecast_repository, read_repository


def build_ingredient_forecast(db: Session, *, restaurant_id: UUID, run_id: UUID) -> int:
    """Work out the run's ingredient forecast again, replacing any saved one. Returns the
    number of ingredient-day rows saved. Does not commit, so it can be saved together with
    the run."""
    forecast_repository.delete_forecast(db, restaurant_id=restaurant_id, run_id=run_id)
    return forecast_repository.insert_forecast(db, restaurant_id=restaurant_id, run_id=run_id)


def rebuild_latest_forecast(db: Session, *, restaurant_id: UUID) -> int:
    """Build the latest finished run's ingredient forecast again from its dish forecast, so a
    recipe saved (or usage recalculated) after the run shows in the forecast straight away
    instead of after the next run. Returns the rows saved, 0 when there is no run yet. Does
    not commit."""
    run = read_repository.latest_run(db, restaurant_id=restaurant_id)
    if run is None:
        return 0
    return build_ingredient_forecast(db, restaurant_id=restaurant_id, run_id=run.id)
