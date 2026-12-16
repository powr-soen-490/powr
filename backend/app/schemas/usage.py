# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Response models for ingredient usage. Quantities are in the ingredient's base unit."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class UsageRecomputed(BaseModel):
    rows: int  # day, dish and ingredient rows saved


class DayUsage(BaseModel):
    business_date: date
    quantity: Decimal


class DayForecast(BaseModel):
    business_date: date
    p10: Decimal
    p50: Decimal
    p90: Decimal


class DishUsage(BaseModel):
    dish_name: str
    quantity: Decimal


class IngredientUsage(BaseModel):
    id: UUID
    name: str
    kind: str
    base_unit: str
    history: list[DayUsage]
    forecast: list[DayForecast]
    dishes: list[DishUsage]


class ForecastRun(BaseModel):
    id: UUID
    finished_at: datetime
    training_end: date
    # the run did not beat "same as last week" in its backtest: plan with more margin
    low_confidence: bool


class UnmappedDish(BaseModel):
    name: str
    plates: Decimal
    revenue: Decimal


class RecipeCoverage(BaseModel):
    start: date
    end: date
    plates: Decimal
    unmapped_plates: Decimal
    revenue: Decimal
    unmapped_revenue: Decimal
    mapped_share: Decimal
    low_coverage: bool
    top_unmapped: list[UnmappedDish]


class UsageOverview(BaseModel):
    history_start: date | None
    history_end: date | None
    run: ForecastRun | None
    coverage: RecipeCoverage | None
    ingredients: list[IngredientUsage]
