# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Per-dish XGBoost quantile models and recursive 14-day forecasts."""

from collections import defaultdict
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from math import nan

import numpy as np
import xgboost as xgb

from app.modules.forecasting.features import (
    FEATURE_HISTORY_DAYS,
    FeatureValue,
    TrainingFeatureRow,
    features_for_day,
    holiday_event,
)
from app.modules.forecasting.holiday_effects import estimate_holiday_effects
from app.modules.forecasting.repository import DailyDishSales

# Saved with each run; change it whenever features, targets or the fallback change meaning.
MODEL_VERSION = f"dish-quantile-xgboost-2/xgboost-{xgb.__version__}"
QUANTILES = (("p10", 0.1), ("p50", 0.5), ("p90", 0.9))
FORECAST_HORIZON_DAYS = 14
MIN_XGBOOST_HISTORY_DAYS = 56
DEFAULT_NUM_BOOST_ROUND = 300
DEFAULT_XGBOOST_PARAMETERS: Mapping[str, int | float | str] = {
    "tree_method": "hist",
    "eta": 0.05,
    "max_depth": 4,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "nthread": 1,
    "seed": 42,
}


@dataclass(frozen=True)
class DishQuantileModel:
    item_id: str
    item_name: str
    feature_names: tuple[str, ...]
    p10: xgb.Booster | None
    p50: xgb.Booster | None
    p90: xgb.Booster | None
    low_confidence: bool


@dataclass(frozen=True)
class DailyQuantileForecast:
    item_id: str
    item_name: str
    business_date: date
    p10: Decimal
    p50: Decimal
    p90: Decimal
    low_confidence: bool


@dataclass(frozen=True)
class TrainedForecast:
    models: dict[str, DishQuantileModel]
    forecasts: list[DailyQuantileForecast]
    # the effect of each holiday event in the forecast days, by event name
    holiday_effects: dict[str, Decimal]

    @property
    def low_confidence_items(self) -> int:
        return sum(model.low_confidence for model in self.models.values())


def train_and_forecast(
    history: list[DailyDishSales],
    features: list[TrainingFeatureRow],
    *,
    training_start: date,
    origin: date,
    parameters: Mapping[str, int | float | str] | None = None,
    num_boost_round: int = DEFAULT_NUM_BOOST_ROUND,
) -> TrainedForecast:
    """Train on feature rows in [training_start, origin) and forecast 14 days from origin.

    Only dishes with sales history in the FEATURE_HISTORY_DAYS before the origin are kept, as
    their forecasts need it. Forecasts on holiday events are then scaled by the restaurant's
    holiday effects, learned from all history before the origin (older than training_start
    too), so pass as much history as is imported.
    """
    training_rows = [row for row in features if training_start <= row.business_date < origin]
    if not training_rows:
        raise ValueError(f"No training rows before {origin.isoformat()}.")
    models = train_dish_models(
        training_rows, parameters=parameters, num_boost_round=num_boost_round
    )
    return forecast_from_models(models, history, origin=origin)


def forecast_from_models(
    models: Mapping[str, DishQuantileModel],
    history: list[DailyDishSales],
    *,
    origin: date,
) -> TrainedForecast:
    """Forecast 14 days from origin with models that are already trained (issue #164).

    A rollback uses this with a promoted run's saved models: no retraining. Only dishes with
    sales in the FEATURE_HISTORY_DAYS before the origin are forecast, and holiday effects are
    learned again from all history before the origin.
    """
    recent_start = origin - timedelta(days=FEATURE_HISTORY_DAYS)
    recent = [
        row
        for row in history
        if recent_start <= row.business_date < origin and row.item_id in models
    ]
    recent_items = {row.item_id for row in recent}
    forecastable = {item: model for item, model in models.items() if item in recent_items}
    forecasts = forecast_dishes(forecastable, recent, start=origin)

    effects = estimate_holiday_effects(history, before=origin)
    applied: dict[str, Decimal] = {}
    adjusted: list[DailyQuantileForecast] = []
    for forecast in forecasts:
        event = holiday_event(forecast.business_date)
        effect = effects.get(event) if event else None
        if event and effect is not None:
            applied[event] = effect
            forecast = replace(
                forecast,
                p10=forecast.p10 * effect,
                p50=forecast.p50 * effect,
                p90=forecast.p90 * effect,
            )
        adjusted.append(forecast)
    return TrainedForecast(models=forecastable, forecasts=adjusted, holiday_effects=applied)


def train_dish_models(
    rows: list[TrainingFeatureRow],
    *,
    parameters: Mapping[str, int | float | str] | None = None,
    num_boost_round: int = DEFAULT_NUM_BOOST_ROUND,
    max_workers: int | None = None,
) -> dict[str, DishQuantileModel]:
    """Train quantile boosters per dish, or mark short-history dishes for fallback.

    Dishes train in parallel threads (XGBoost releases the GIL while training); each booster
    uses one thread and a fixed seed, so results do not depend on max_workers.
    """
    if num_boost_round < 1:
        raise ValueError("num_boost_round must be at least one.")
    if not rows:
        raise ValueError("At least one training row is required.")

    grouped: dict[str, list[TrainingFeatureRow]] = defaultdict(list)
    for row in rows:
        grouped[row.item_id].append(row)

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        trained = pool.map(
            lambda item_rows: _train_dish(
                item_rows, parameters=parameters, num_boost_round=num_boost_round
            ),
            grouped.values(),
        )
        return {model.item_id: model for model in trained}


def forecast_dishes(
    models: Mapping[str, DishQuantileModel],
    history: list[DailyDishSales],
    *,
    start: date | None = None,
) -> list[DailyQuantileForecast]:
    """Forecast 14 days recursively, feeding each day's P50 back as demand history.

    The 14 days begin at start, or, without it, the day after each dish's own last history
    row. Days between a dish's last row and start (a gap in import coverage) stay missing,
    so lag and rolling features that would need them are missing, as in training.
    """
    grouped: dict[str, list[DailyDishSales]] = defaultdict(list)
    for row in history:
        if row.item_id in models:
            grouped[row.item_id].append(row)

    forecasts: list[DailyQuantileForecast] = []
    for item_id, model in models.items():
        item_history = sorted(grouped[item_id], key=lambda row: row.business_date)
        if not item_history:
            raise ValueError(f"No sales history was supplied for item {item_id!r}.")
        first_day = start or item_history[-1].business_date + timedelta(days=1)
        if item_history[-1].business_date >= first_day:
            raise ValueError(
                f"History for item {item_id!r} reaches the first forecast day "
                f"{first_day.isoformat()}."
            )
        forecasts.extend(_forecast_dish(model, item_history, first_day))
    return forecasts


def _train_dish(
    rows: list[TrainingFeatureRow],
    *,
    parameters: Mapping[str, int | float | str] | None,
    num_boost_round: int,
) -> DishQuantileModel:
    ordered = sorted(rows, key=lambda row: row.business_date)
    feature_names = tuple(ordered[0].features)
    if any(tuple(row.features) != feature_names for row in ordered):
        raise ValueError(f"Inconsistent feature columns for item {ordered[0].item_id!r}.")
    if any(not row.target.is_finite() or row.target < 0 for row in ordered):
        raise ValueError(
            f"Training targets for item {ordered[0].item_id!r} must be finite and nonnegative."
        )
    if len(ordered) < MIN_XGBOOST_HISTORY_DAYS:
        first = ordered[0]
        return DishQuantileModel(
            item_id=first.item_id,
            item_name=first.item_name,
            feature_names=feature_names,
            p10=None,
            p50=None,
            p90=None,
            low_confidence=True,
        )

    matrix = xgb.DMatrix(
        np.array([_feature_vector(row.features, feature_names) for row in ordered]),
        label=np.array([float(row.target) for row in ordered]),
        feature_names=list(feature_names),
    )
    models: dict[str, xgb.Booster] = {}
    for name, alpha in QUANTILES:
        model_parameters: dict[str, int | float | str] = dict(DEFAULT_XGBOOST_PARAMETERS)
        if parameters is not None:
            model_parameters.update(parameters)
        model_parameters.update({"objective": "reg:quantileerror", "quantile_alpha": alpha})
        models[name] = xgb.train(model_parameters, matrix, num_boost_round=num_boost_round)

    first = ordered[0]
    return DishQuantileModel(
        item_id=first.item_id,
        item_name=first.item_name,
        feature_names=feature_names,
        p10=models["p10"],
        p50=models["p50"],
        p90=models["p90"],
        low_confidence=False,
    )


def _forecast_dish(
    model: DishQuantileModel, history: list[DailyDishSales], first_day: date
) -> list[DailyQuantileForecast]:
    if model.low_confidence:
        return _forecast_low_confidence(model, history, first_day)
    if model.p10 is None or model.p50 is None or model.p90 is None:
        raise ValueError(f"Quantile models are incomplete for item {model.item_id!r}.")

    quantities = {row.business_date: row.quantity for row in history}
    if len(quantities) != len(history):
        raise ValueError(f"Duplicate history date for item {model.item_id!r}.")
    forecasts: list[DailyQuantileForecast] = []
    latest = history[-1]
    for offset in range(FORECAST_HORIZON_DAYS):
        forecast_date = first_day + timedelta(days=offset)
        features = features_for_day(
            DailyDishSales(
                item_id=model.item_id,
                item_name=model.item_name,
                business_date=forecast_date,
                quantity=Decimal(0),
                price=latest.price,
            ),
            quantities,
        )
        vector = np.array([_feature_vector(features, model.feature_names)])
        predictions = sorted(
            max(0.0, float(booster.inplace_predict(vector)[0]))
            for booster in (model.p10, model.p50, model.p90)
        )
        p10, p50, p90 = (Decimal(str(value)) for value in predictions)
        forecasts.append(
            DailyQuantileForecast(
                item_id=model.item_id,
                item_name=model.item_name,
                business_date=forecast_date,
                p10=p10,
                p50=p50,
                p90=p90,
                low_confidence=False,
            )
        )
        quantities[forecast_date] = p50
    return forecasts


def _forecast_low_confidence(
    model: DishQuantileModel, history: list[DailyDishSales], first_day: date
) -> list[DailyQuantileForecast]:
    """Average each weekday over the 28 days before first_day."""
    trailing = [
        row for row in history if first_day - timedelta(days=28) <= row.business_date < first_day
    ]
    if not trailing:
        raise ValueError(
            f"No sales for item {model.item_id!r} in the 28 days before {first_day.isoformat()}."
        )
    forecasts: list[DailyQuantileForecast] = []
    for offset in range(FORECAST_HORIZON_DAYS):
        forecast_date = first_day + timedelta(days=offset)
        weekday_sales = [
            row.quantity
            for row in trailing
            if row.business_date.weekday() == forecast_date.weekday()
        ]
        observations = weekday_sales or [row.quantity for row in trailing]
        average = sum(observations, Decimal(0)) / len(observations)
        forecasts.append(
            DailyQuantileForecast(
                item_id=model.item_id,
                item_name=model.item_name,
                business_date=forecast_date,
                p10=average,
                p50=average,
                p90=average,
                low_confidence=True,
            )
        )
    return forecasts


def _feature_vector(
    features: Mapping[str, FeatureValue], feature_names: tuple[str, ...]
) -> list[float]:
    if set(features) != set(feature_names):
        raise ValueError("Feature columns do not match the model's training columns.")
    values: list[float] = []
    for name in feature_names:
        value = features[name]
        values.append(nan if value is None else float(value))
    return values
