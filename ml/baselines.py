# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Evaluate simple 14-day demand baselines on complete daily item histories."""

import argparse
import csv
import json
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from itertools import pairwise
from pathlib import Path
from typing import TypedDict

HORIZON = 14
SEASON = 7
AVERAGE_WINDOW = 28
MIN_HISTORY = 56
ORIGINS = 12


@dataclass
class Totals:
    absolute_error: Decimal = Decimal(0)
    error: Decimal = Decimal(0)
    actual: Decimal = Decimal(0)
    scaled_error: Decimal = Decimal(0)
    count: int = 0
    mase_predictions: int = 0
    mase_skipped_item_origins: int = 0


class Metrics(TypedDict):
    wape: str | None
    bias: str | None
    mase: str | None
    predictions: int
    mase_predictions: int
    mase_skipped_item_origins: int


class BacktestResult(TypedDict):
    first_forecast_date: str
    last_forecast_date: str
    origins: int
    horizon_days: int
    items: int
    metrics: dict[str, Metrics]


def load_history(path: Path) -> dict[str, list[tuple[date, Decimal]]]:
    """Read one row per item per calendar day; do not infer missing sales as zero."""
    history: dict[str, list[tuple[date, Decimal]]] = {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames is None or not {"item_id", "date", "quantity"} <= set(
            reader.fieldnames
        ):
            raise ValueError("CSV must have item_id, date, and quantity columns")
        for line, row in enumerate(reader, start=2):
            try:
                item_id = row["item_id"].strip()
                day = date.fromisoformat(row["date"])
                quantity = Decimal(row["quantity"])
                if not item_id or not quantity.is_finite() or quantity < 0:
                    raise ValueError("item_id and a finite nonnegative quantity are required")
            except (ValueError, InvalidOperation, AttributeError, KeyError, TypeError) as exc:
                raise ValueError(f"Invalid CSV row {line}: {exc}") from exc
            history.setdefault(item_id, []).append((day, quantity))
    if not history:
        raise ValueError("CSV contains no sales history")
    for item_id, rows in history.items():
        rows.sort(key=lambda row: row[0])
        for previous, current in pairwise(rows):
            if current[0] - previous[0] != timedelta(days=1):
                raise ValueError(f"Item {item_id!r} has a missing or duplicate day")
    return history


def forecasts(training: list[Decimal]) -> dict[str, list[Decimal]]:
    """Repeat the last week or use the mean of the last four weeks."""
    if len(training) < MIN_HISTORY:
        raise ValueError(f"At least {MIN_HISTORY} days of training history are required")
    mean = sum(training[-AVERAGE_WINDOW:], Decimal(0)) / AVERAGE_WINDOW
    return {
        "seasonal_naive": [training[-SEASON + day % SEASON] for day in range(HORIZON)],
        "moving_average": [mean] * HORIZON,
    }


def evaluate(history: dict[str, list[tuple[date, Decimal]]]) -> BacktestResult:
    """Backtest twelve weekly origins, ending at the last available common date."""
    if not history:
        raise ValueError("At least one item is required")
    series = list(history.values())
    dates = [day for day, _ in series[0]]
    for rows in series:
        if [day for day, _ in rows] != dates:
            raise ValueError("All items must have the same continuous date range")
        if any(b[0] - a[0] != timedelta(days=1) for a, b in pairwise(rows)):
            raise ValueError("Each item must have one row per calendar day")
    earliest = len(dates) - HORIZON - SEASON * (ORIGINS - 1)
    if earliest < MIN_HISTORY:
        raise ValueError(
            f"At least {MIN_HISTORY + HORIZON + SEASON * (ORIGINS - 1)} days are required"
        )

    totals = {name: Totals() for name in ("seasonal_naive", "moving_average")}
    for origin in range(earliest, len(dates) - HORIZON + 1, SEASON):
        for rows in series:
            values = [quantity for _, quantity in rows]
            training = values[:origin]
            actual = values[origin : origin + HORIZON]
            scale = sum(
                (abs(training[i] - training[i - SEASON]) for i in range(SEASON, len(training))),
                Decimal(0),
            ) / (len(training) - SEASON)
            for name, predicted in forecasts(training).items():
                result = totals[name]
                if not scale:
                    result.mase_skipped_item_origins += 1
                for prediction, observed in zip(predicted, actual, strict=True):
                    error = prediction - observed
                    result.absolute_error += abs(error)
                    result.error += error
                    result.actual += observed
                    result.count += 1
                    if scale:
                        result.scaled_error += abs(error) / scale
                        result.mase_predictions += 1

    metrics: dict[str, Metrics] = {}
    for name, total in totals.items():
        metrics[name] = {
            "wape": str(total.absolute_error / total.actual) if total.actual else None,
            "bias": str(total.error / total.actual) if total.actual else None,
            "mase": (
                str(total.scaled_error / total.mase_predictions) if total.mase_predictions else None
            ),
            "predictions": total.count,
            "mase_predictions": total.mase_predictions,
            "mase_skipped_item_origins": total.mase_skipped_item_origins,
        }
    return {
        "first_forecast_date": dates[earliest].isoformat(),
        "last_forecast_date": dates[-1].isoformat(),
        "origins": ORIGINS,
        "horizon_days": HORIZON,
        "items": len(history),
        "metrics": metrics,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="Complete daily history CSV")
    args = parser.parse_args()
    try:
        result = evaluate(load_history(args.csv))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Error: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
