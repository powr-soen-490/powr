#!/usr/bin/env python
# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Demo of the dish demand forecast on a restaurant's imported sales (issue #183).

Needs the database running (DATABASE_URL in the repository's .env) and sales imported from
Toast. From backend/:

    python scripts/forecast_demo.py backtest --restaurant <id> --start 2025-12-01 --end 2026-12-03
    python scripts/forecast_demo.py compare --restaurant <id> --origin 2025-11-24
    python scripts/forecast_demo.py run --restaurant <id> --start 2025-12-01 --end 2026-12-03

backtest  12-week rolling backtest of the model against seasonal naive (several minutes).
compare   trains on the year before --origin, forecasts the 14 days from it and prints the
          forecast next to what sold, day by day, with holidays marked (about a minute).
run       a complete forecast run, saved in forecast_runs and dish_forecasts. Changed
          settings go through the promotion gate (issue #164): after a --rounds 50 run,
          --rounds 1 shows a rejection.

--rounds 50 trains about six times faster than the default and was as accurate on Mykonos
Grill's sales. Only totals and dish names are printed; nothing leaves this machine.
"""

import argparse
import sys
from collections import defaultdict
from collections.abc import Iterable
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import create_session_factory  # noqa: E402
from app.modules.forecasting.backtest import BacktestResult, seasonal_naive  # noqa: E402
from app.modules.forecasting.features import (  # noqa: E402
    build_training_features,
    holiday_event,
    is_holiday,
)
from app.modules.forecasting.model import (  # noqa: E402
    DEFAULT_NUM_BOOST_ROUND,
    FORECAST_HORIZON_DAYS,
    DailyQuantileForecast,
    train_and_forecast,
)
from app.modules.forecasting.repository import DailyDishSales  # noqa: E402
from app.modules.forecasting.service import (  # noqa: E402
    HISTORY_BEFORE_TRAINING_DAYS,
    backtest_models,
    get_training_data,
    run_forecast,
)

TOAST = "TOAST"


def main() -> None:
    args = _parser().parse_args()
    session_factory = create_session_factory(str(get_settings().database_url))
    with session_factory() as db:
        try:
            args.command(db, args)
        except ValueError as exc:
            sys.exit(f"Error: {exc}")


def show_backtest(db: Session, args: argparse.Namespace) -> None:
    print(f"Backtesting {args.start} to {args.end} with {args.rounds} boosting rounds...")
    result = backtest_models(
        db,
        restaurant_id=args.restaurant,
        provider=args.provider,
        start_date=args.start,
        end_date=args.end,
        training_days=args.training_days,
        num_boost_round=args.rounds,
    )
    _print_backtest(result)


def show_comparison(db: Session, args: argparse.Namespace) -> None:
    origin: date = args.origin
    training_start = origin - timedelta(days=args.training_days)
    last_day = origin + timedelta(days=FORECAST_HORIZON_DAYS - 1)
    history = get_training_data(
        db,
        restaurant_id=args.restaurant,
        provider=args.provider,
        start_date=training_start - timedelta(days=HISTORY_BEFORE_TRAINING_DAYS),
        end_date=last_day,
    )
    print(f"Training on {training_start} to {origin - timedelta(days=1)}...")
    trained = train_and_forecast(
        history,
        build_training_features(history),
        training_start=training_start,
        origin=origin,
        num_boost_round=args.rounds,
    )
    print(
        f"{len(trained.models)} dishes, {trained.low_confidence_items} on the low-confidence "
        "fallback. Quantities are totals over all dishes; P10-P90 sums each dish's range."
    )
    for event, effect in sorted(trained.holiday_effects.items()):
        print(f"Holiday effect {event}: forecasts x {effect:.2f}, learned from earlier years")
    print()
    _print_days(trained.forecasts, history, origin)
    _print_top_dishes(trained.forecasts, history, origin, args.top)


def save_run(db: Session, args: argparse.Namespace) -> None:
    print(f"Running a forecast trained on {args.start} to {args.end}...")
    result = run_forecast(
        db,
        restaurant_id=args.restaurant,
        provider=args.provider,
        training_start=args.start,
        training_end=args.end,
        num_boost_round=args.rounds,
    )
    model, naive = result.metrics["model"], result.metrics["seasonal_naive"]
    print(f"Backtest WAPE: model {_wape(model)}, seasonal naive {_wape(naive)}")
    promotion = result.metrics["promotion"]
    reason = promotion["reason"] if isinstance(promotion, dict) else ""
    if result.status != "done":
        print(f"Run {result.run_id} was rejected; the live run keeps serving. {reason}")
        return
    training = result.metrics["training"]
    print(f"Run {result.run_id} is live: {len(result.forecasts)} dish forecasts, {training}")
    print(reason)


def _print_backtest(result: BacktestResult) -> None:
    print(f"\n{'':16}{'WAPE':>8}{'Bias':>8}{'MASE':>8}")
    for name, metrics in (("Model (P50)", result.model), ("Seasonal naive", result.seasonal_naive)):
        print(
            f"{name:16}{_number(metrics.wape, 3):>8}{_number(metrics.bias, 3):>8}"
            f"{_number(metrics.mase, 3):>8}"
        )
    print(f"\nBeats seasonal naive: {'yes' if result.beats_seasonal_naive else 'no'}\n")
    print(f"{'Forecast from':14}{'Dishes':>7}{'Fallback':>9}{'Model':>8}{'Naive':>8}")
    for origin in result.origins:
        print(
            f"{origin.first_forecast_date!s:14}{origin.items:>7}{origin.low_confidence_items:>9}"
            f"{_number(origin.model_wape, 3):>8}{_number(origin.seasonal_naive_wape, 3):>8}"
        )


def _print_days(
    forecasts: list[DailyQuantileForecast], history: list[DailyDishSales], origin: date
) -> None:
    actual = _totals((row.business_date, row.quantity) for row in history)
    naive = _naive_totals(forecasts, history, origin)
    p10 = _totals((row.business_date, row.p10) for row in forecasts)
    p50 = _totals((row.business_date, row.p50) for row in forecasts)
    p90 = _totals((row.business_date, row.p90) for row in forecasts)

    print(f"{'Date':12}{'Day':5}{'Event':24}{'Actual':>8}{'P50':>8}{'P10-P90':>16}{'Naive':>8}")
    model_error = naive_error = sold = Decimal(0)
    for offset in range(FORECAST_HORIZON_DAYS):
        day = origin + timedelta(days=offset)
        band = f"{_number(p10.get(day), 0)}-{_number(p90.get(day), 0)}"
        print(
            f"{day!s:12}{day:%a}  {_event_label(day):24}"
            f"{_number(actual.get(day), 0):>8}{_number(p50.get(day), 1):>8}{band:>16}"
            f"{_number(naive.get(day), 0):>8}"
        )
        if day in actual and day in naive:
            sold += actual[day]
            model_error += abs(p50.get(day, Decimal(0)) - actual[day])
            naive_error += abs(naive[day] - actual[day])
    if sold:
        print(
            f"\nWAPE of daily totals: model {_number(model_error / sold, 3)}, "
            f"seasonal naive {_number(naive_error / sold, 3)}"
        )


def _print_top_dishes(
    forecasts: list[DailyQuantileForecast],
    history: list[DailyDishSales],
    origin: date,
    top: int,
) -> None:
    end = origin + timedelta(days=FORECAST_HORIZON_DAYS)
    sold: dict[str, Decimal] = defaultdict(Decimal)
    names: dict[str, str] = {}
    for row in history:
        if origin <= row.business_date < end:
            sold[row.item_id] += row.quantity
            names[row.item_id] = f"{row.item_name} (${row.price})" if row.price else row.item_name
    if top < 1:
        return
    forecast = _totals((row.item_id, row.p50) for row in forecasts)

    print(f"\nTop {top} dishes over the 14 days:")
    print(f"{'Dish':45}{'Actual':>8}{'P50':>8}")
    for item_id in sorted(sold, key=lambda item: -sold[item])[:top]:
        print(
            f"{names[item_id][:44]:45}{sold[item_id]:>8.0f}{_number(forecast.get(item_id), 1):>8}"
        )


def _event_label(day: date) -> str:
    event = holiday_event(day)
    if event:
        return event.replace("_", " ")[:23]
    return "public holiday" if is_holiday(day) else ""


def _naive_totals(
    forecasts: list[DailyQuantileForecast], history: list[DailyDishSales], origin: date
) -> dict[date, Decimal]:
    quantities: dict[str, dict[date, Decimal]] = defaultdict(dict)
    for row in history:
        quantities[row.item_id][row.business_date] = row.quantity
    totals: dict[date, Decimal] = defaultdict(Decimal)
    for forecast in forecasts:
        value = seasonal_naive(quantities[forecast.item_id], origin, forecast.business_date)
        if value is not None:
            totals[forecast.business_date] += value
    return totals


def _totals[K](pairs: Iterable[tuple[K, Decimal]]) -> dict[K, Decimal]:
    totals: dict[K, Decimal] = defaultdict(Decimal)
    for key, value in pairs:
        totals[key] += value
    return totals


def _number(value: Decimal | None, places: int) -> str:
    return "-" if value is None else f"{value:.{places}f}"


def _wape(metrics: object) -> str:
    wape = metrics.get("wape") if isinstance(metrics, dict) else None
    return "-" if wape is None else f"{Decimal(wape):.3f}"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--restaurant", type=UUID, required=True, help="restaurant id")
    common.add_argument("--provider", default=TOAST)
    common.add_argument("--rounds", type=int, default=DEFAULT_NUM_BOOST_ROUND)

    backtest = commands.add_parser("backtest", parents=[common], help="model vs seasonal naive")
    backtest.add_argument("--start", type=date.fromisoformat, required=True)
    backtest.add_argument("--end", type=date.fromisoformat, required=True)
    backtest.add_argument("--training-days", type=int, help="cap each origin's training window")
    backtest.set_defaults(command=show_backtest)

    compare = commands.add_parser("compare", parents=[common], help="14 days, forecast vs sold")
    compare.add_argument("--origin", type=date.fromisoformat, required=True)
    compare.add_argument("--training-days", type=int, default=365)
    compare.add_argument("--top", type=int, default=5)
    compare.set_defaults(command=show_comparison)

    run = commands.add_parser("run", parents=[common], help="save a forecast run")
    run.add_argument("--start", type=date.fromisoformat, required=True)
    run.add_argument("--end", type=date.fromisoformat, required=True)
    run.set_defaults(command=save_run)
    return parser


if __name__ == "__main__":
    main()
