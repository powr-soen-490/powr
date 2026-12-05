# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Rolling-origin backtest of the per-dish models against a seasonal-naive baseline.

At each weekly origin the models are trained only on sales before that day, then forecast the
next 14 days, which are compared with what actually sold. The baseline repeats the week before
the origin. Both are scored on the same item-days, so their metrics are directly comparable.
"""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.modules.forecasting.features import (
    LAGS,
    ROLLING_WINDOWS,
    TrainingFeatureRow,
    build_training_features,
)
from app.modules.forecasting.model import (
    DEFAULT_NUM_BOOST_ROUND,
    FORECAST_HORIZON_DAYS,
    MIN_XGBOOST_HISTORY_DAYS,
    DailyQuantileForecast,
    forecast_dishes,
    train_dish_models,
)
from app.modules.forecasting.repository import DailyDishSales

DEFAULT_ORIGINS = 12
ORIGIN_STEP_DAYS = 7
SEASON_DAYS = 7
# The longest lag or rolling window: the history a forecast needs before its first day.
FEATURE_HISTORY_DAYS = max(*LAGS, *ROLLING_WINDOWS)

type Parameters = Mapping[str, int | float | str]


@dataclass(frozen=True)
class ForecastMetrics:
    """WAPE and bias are relative to actual sales; positive bias means over-forecasting."""

    wape: Decimal | None
    bias: Decimal | None
    mase: Decimal | None
    predictions: int
    mase_predictions: int
    mase_skipped_item_origins: int

    def as_json(self) -> dict[str, str | int | None]:
        return {
            "wape": _text(self.wape),
            "bias": _text(self.bias),
            "mase": _text(self.mase),
            "predictions": self.predictions,
            "mase_predictions": self.mase_predictions,
            "mase_skipped_item_origins": self.mase_skipped_item_origins,
        }


@dataclass(frozen=True)
class OriginResult:
    first_forecast_date: date
    training_start: date
    items: int
    low_confidence_items: int
    model_wape: Decimal | None
    seasonal_naive_wape: Decimal | None


@dataclass(frozen=True)
class BacktestResult:
    origins: tuple[OriginResult, ...]
    model: ForecastMetrics
    seasonal_naive: ForecastMetrics

    @property
    def beats_seasonal_naive(self) -> bool:
        model, naive = self.model.wape, self.seasonal_naive.wape
        return model is not None and naive is not None and model < naive

    def as_metrics(self) -> dict[str, object]:
        """A JSON-ready summary for forecast_runs.metrics; decimals are strings."""
        return {
            "backtest": {
                "origins": len(self.origins),
                "horizon_days": FORECAST_HORIZON_DAYS,
                "first_forecast_date": self.origins[0].first_forecast_date.isoformat(),
                "last_forecast_date": (
                    self.origins[-1].first_forecast_date + timedelta(days=FORECAST_HORIZON_DAYS - 1)
                ).isoformat(),
                "beats_seasonal_naive": self.beats_seasonal_naive,
            },
            "model": self.model.as_json(),
            "seasonal_naive": self.seasonal_naive.as_json(),
            "per_origin": [
                {
                    "first_forecast_date": origin.first_forecast_date.isoformat(),
                    "training_start": origin.training_start.isoformat(),
                    "items": origin.items,
                    "low_confidence_items": origin.low_confidence_items,
                    "model_wape": _text(origin.model_wape),
                    "seasonal_naive_wape": _text(origin.seasonal_naive_wape),
                }
                for origin in self.origins
            ],
        }


@dataclass(frozen=True)
class _Settings:
    training_start: date
    training_days: int | None
    parameters: Parameters | None
    num_boost_round: int


@dataclass
class _Totals:
    absolute_error: Decimal = Decimal(0)
    error: Decimal = Decimal(0)
    actual: Decimal = Decimal(0)
    scaled_error: Decimal = Decimal(0)
    predictions: int = 0
    mase_predictions: int = 0
    mase_skipped_item_origins: int = 0

    def add(self, prediction: Decimal, actual: Decimal, scale: Decimal | None) -> None:
        error = prediction - actual
        self.absolute_error += abs(error)
        self.error += error
        self.actual += actual
        self.predictions += 1
        if scale:
            self.scaled_error += abs(error) / scale
            self.mase_predictions += 1

    def wape(self) -> Decimal | None:
        return self.absolute_error / self.actual if self.actual else None

    def metrics(self) -> ForecastMetrics:
        return ForecastMetrics(
            wape=self.wape(),
            bias=self.error / self.actual if self.actual else None,
            mase=self.scaled_error / self.mase_predictions if self.mase_predictions else None,
            predictions=self.predictions,
            mase_predictions=self.mase_predictions,
            mase_skipped_item_origins=self.mase_skipped_item_origins,
        )


def run_backtest(
    history: list[DailyDishSales],
    *,
    training_start: date | None = None,
    training_days: int | None = None,
    origins: int = DEFAULT_ORIGINS,
    parameters: Parameters | None = None,
    num_boost_round: int = DEFAULT_NUM_BOOST_ROUND,
) -> BacktestResult:
    """Backtest weekly origins whose last 14-day horizon ends on the last history date.

    Rows before training_start only serve as lag and rolling-mean history. With training_days,
    each origin trains on at most that many days before it; otherwise on everything from
    training_start. Item-days missing from history (outside import coverage) are not scored.
    """
    if origins < 1:
        raise ValueError("origins must be at least one.")
    if training_days is not None and training_days < 1:
        raise ValueError("training_days must be at least one.")
    if not history:
        raise ValueError("At least one sales row is required.")

    start = training_start or min(row.business_date for row in history)
    last_day = max(row.business_date for row in history)
    first_origin = last_day - timedelta(
        days=FORECAST_HORIZON_DAYS - 1 + ORIGIN_STEP_DAYS * (origins - 1)
    )
    if (first_origin - start).days < MIN_XGBOOST_HISTORY_DAYS:
        needed = MIN_XGBOOST_HISTORY_DAYS + (last_day - first_origin).days + 1
        raise ValueError(f"A {origins}-origin backtest needs at least {needed} days of history.")

    settings = _Settings(start, training_days, parameters, num_boost_round)
    features = build_training_features(history)
    quantities = _quantities_by_item(history)
    model_totals, naive_totals = _Totals(), _Totals()
    results = tuple(
        _evaluate_origin(
            first_origin + timedelta(days=ORIGIN_STEP_DAYS * index),
            history,
            features,
            quantities,
            settings,
            (model_totals, naive_totals),
        )
        for index in range(origins)
    )
    return BacktestResult(
        origins=results, model=model_totals.metrics(), seasonal_naive=naive_totals.metrics()
    )


def seasonal_naive(quantities: Mapping[date, Decimal], origin: date, day: date) -> Decimal | None:
    """The quantity sold on the same weekday in the last week before the origin."""
    offset = (day - origin).days % SEASON_DAYS
    return quantities.get(origin - timedelta(days=SEASON_DAYS - offset))


def _evaluate_origin(
    origin: date,
    history: list[DailyDishSales],
    features: list[TrainingFeatureRow],
    quantities: Mapping[str, Mapping[date, Decimal]],
    settings: _Settings,
    overall: tuple[_Totals, _Totals],
) -> OriginResult:
    window_start = settings.training_start
    if settings.training_days is not None:
        window_start = max(window_start, origin - timedelta(days=settings.training_days))
    forecasts, items, low_confidence = _forecast_from(
        origin, window_start, history, features, settings
    )

    model_totals, naive_totals = _Totals(), _Totals()
    scales: dict[str, Decimal | None] = {}
    for forecast in forecasts:
        item_quantities = quantities[forecast.item_id]
        actual = item_quantities.get(forecast.business_date)
        naive = seasonal_naive(item_quantities, origin, forecast.business_date)
        if actual is None or naive is None:
            continue
        if forecast.item_id not in scales:
            scales[forecast.item_id] = _seasonal_scale(item_quantities, window_start, origin)
            if not scales[forecast.item_id]:
                for totals in (model_totals, naive_totals, *overall):
                    totals.mase_skipped_item_origins += 1
        scale = scales[forecast.item_id]
        for totals, prediction in (
            (model_totals, forecast.p50),
            (naive_totals, naive),
            (overall[0], forecast.p50),
            (overall[1], naive),
        ):
            totals.add(prediction, actual, scale)

    return OriginResult(
        first_forecast_date=origin,
        training_start=window_start,
        items=items,
        low_confidence_items=low_confidence,
        model_wape=model_totals.wape(),
        seasonal_naive_wape=naive_totals.wape(),
    )


def _forecast_from(
    origin: date,
    window_start: date,
    history: list[DailyDishSales],
    features: list[TrainingFeatureRow],
    settings: _Settings,
) -> tuple[list[DailyQuantileForecast], int, int]:
    """Train on [window_start, origin) and forecast 14 days from the origin."""
    training_rows = [row for row in features if window_start <= row.business_date < origin]
    if not training_rows:
        raise ValueError(f"No training rows before the origin {origin.isoformat()}.")
    models = train_dish_models(
        training_rows, parameters=settings.parameters, num_boost_round=settings.num_boost_round
    )
    # Features look back at most FEATURE_HISTORY_DAYS, so older history is not needed.
    recent_start = origin - timedelta(days=FEATURE_HISTORY_DAYS)
    recent = [
        row
        for row in history
        if recent_start <= row.business_date < origin and row.item_id in models
    ]
    recent_items = {row.item_id for row in recent}
    forecastable = {item: model for item, model in models.items() if item in recent_items}
    low_confidence = sum(model.low_confidence for model in forecastable.values())
    return forecast_dishes(forecastable, recent), len(forecastable), low_confidence


def _seasonal_scale(
    quantities: Mapping[date, Decimal], window_start: date, origin: date
) -> Decimal | None:
    """Mean absolute week-over-week change in the training window: the MASE denominator."""
    changes = [
        abs(quantity - quantities[day - timedelta(days=SEASON_DAYS)])
        for day, quantity in quantities.items()
        if window_start <= day - timedelta(days=SEASON_DAYS)
        and day < origin
        and day - timedelta(days=SEASON_DAYS) in quantities
    ]
    return sum(changes, Decimal(0)) / len(changes) if changes else None


def _quantities_by_item(history: list[DailyDishSales]) -> dict[str, dict[date, Decimal]]:
    quantities: dict[str, dict[date, Decimal]] = defaultdict(dict)
    for row in history:
        quantities[row.item_id][row.business_date] = row.quantity
    return quantities


def _text(value: Decimal | None) -> str | None:
    return None if value is None else str(value)
