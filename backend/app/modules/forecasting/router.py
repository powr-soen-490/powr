# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Restaurant-scoped forecast endpoints."""

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.auth import CurrentUserDep, OwnerDep
from app.core.database import get_db
from app.modules.forecasting import read_service, schedule_service
from app.schemas.forecasting import ForecastSchedule, LatestForecast

router = APIRouter(prefix="/api/forecast", tags=["forecast"])
DbSession = Annotated[Session, Depends(get_db)]
STORAGE_ERROR = "Could not access forecast settings. Try again."


@router.get("/schedule", response_model=ForecastSchedule)
def get_schedule(user: CurrentUserDep, db: DbSession) -> ForecastSchedule:
    try:
        frequency, start_day = schedule_service.get_schedule(db, user.restaurant_id)
        return ForecastSchedule.model_validate({"frequency": frequency, "start_day": start_day})
    except schedule_service.ScheduleStorageError as error:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail=STORAGE_ERROR) from error


@router.put("/schedule", response_model=ForecastSchedule)
def save_schedule(payload: ForecastSchedule, user: OwnerDep, db: DbSession) -> ForecastSchedule:
    try:
        schedule_service.save_schedule(db, user.restaurant_id, payload.frequency, payload.start_day)
    except schedule_service.ScheduleStorageError as error:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail=STORAGE_ERROR) from error
    return payload


@router.get("/latest", response_model=LatestForecast | None)
def latest_forecast(user: CurrentUserDep, db: DbSession) -> LatestForecast | None:
    try:
        run = read_service.latest_run(db, user.restaurant_id)
    except read_service.ForecastStorageError as error:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not access forecasts. Try again."
        ) from error
    if run is None:
        return None
    return LatestForecast.model_validate(asdict(run))
