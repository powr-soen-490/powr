# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
import csv
import json
import subprocess
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from baselines import evaluate, forecasts, load_history


def history(values: list[int]) -> dict[str, list[tuple[date, Decimal]]]:
    start = date(2024, 1, 1)
    return {
        "dish": [
            (start + timedelta(days=index), Decimal(value)) for index, value in enumerate(values)
        ]
    }


def test_forecast_does_not_use_future_actuals() -> None:
    training = [Decimal(value) for value in range(56)]
    result = forecasts(training)
    assert result["seasonal_naive"] == training[-7:] * 2
    assert result["moving_average"] == [Decimal("41.5")] * 14


def test_backtest_uses_training_scale_and_reports_bias() -> None:
    result = evaluate(history(list(range(147))))
    seasonal = result["metrics"]["seasonal_naive"]
    assert result["origins"] == 12
    assert seasonal["predictions"] == 168
    assert seasonal["mase"] is not None
    assert seasonal["bias"] is not None
    assert Decimal(seasonal["mase"]) == Decimal("1.5")
    assert Decimal(seasonal["bias"]) < 0


def test_undefined_metrics_are_not_reported_as_zero() -> None:
    result = evaluate(history([0] * 147))
    for metric in result["metrics"].values():
        assert metric["wape"] is None
        assert metric["bias"] is None
        assert metric["mase"] is None


def test_insufficient_or_incomplete_history_is_rejected() -> None:
    with pytest.raises(ValueError, match="147 days"):
        evaluate(history([1] * 146))
    rows = history([1] * 148)
    rows["dish"].pop(30)
    with pytest.raises(ValueError, match="calendar day"):
        evaluate(rows)


@pytest.mark.parametrize(
    "contents",
    [
        "item_id,date,quantity\ndish,2024-01-01,1\ndish,2024-01-01,2\n",
        "item_id,date,quantity\ndish,2024-01-01,NaN\n",
        "item_id,date,quantity\ndish,2024-01-01\n",
    ],
)
def test_invalid_csv_is_rejected(tmp_path: Path, contents: str) -> None:
    path = tmp_path / "history.csv"
    path.write_text(contents, encoding="utf-8")
    with pytest.raises(ValueError):
        load_history(path)


def test_cli_evaluates_daily_csv(tmp_path: Path) -> None:
    path = tmp_path / "history.csv"
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["item_id", "date", "quantity"])
        for day, quantity in history(list(range(147)))["dish"]:
            writer.writerow(["dish", day.isoformat(), quantity])
    completed = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("baselines.py")), str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    result = json.loads(completed.stdout)
    assert result["metrics"]["seasonal_naive"]["predictions"] == 168
