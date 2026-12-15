# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Request and response models for restaurant forecast schedules."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ForecastSchedule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    frequency: Literal["daily", "weekly"]
    start_day: Annotated[int, Field(strict=True, ge=0, le=6)]


class ForecastPoint(BaseModel):
    item_id: str
    item_name: str
    business_date: date
    p10: Decimal
    p50: Decimal
    p90: Decimal
    low_confidence: bool
    holiday: str | None


class LatestForecast(BaseModel):
    run_id: UUID
    finished_at: datetime
    training_end: date
    forecasts: list[ForecastPoint]
    # the run did not beat "same as last week" in its backtest: plan with more margin
    low_confidence: bool
