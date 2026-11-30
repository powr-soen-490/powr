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
        assert metric["mase_skipped_item_origins"] == 12
        assert metric["mase_predictions"] == 0


def test_multi_item_metrics_skip_only_zero_scale_for_mase() -> None:
    normal = history(list(range(147)))["dish"]
    flat = history([10] * 147)["dish"]
    single = evaluate({"normal": normal})["metrics"]
    combined = evaluate({"normal": normal, "flat": flat})["metrics"]
    for name in single:
        assert combined[name]["mase"] == single[name]["mase"]
        assert combined[name]["mase_skipped_item_origins"] == 12
        assert combined[name]["mase_predictions"] == 168
        assert combined[name]["predictions"] == 336
        single_wape = single[name]["wape"]
        combined_wape = combined[name]["wape"]
        assert single_wape is not None
        assert combined_wape is not None
        assert Decimal(combined_wape) < Decimal(single_wape)
    seasonal = combined["seasonal_naive"]
    actual = sum(Decimal(day) for origin in range(56, 134, 7) for day in range(origin, origin + 14))
    assert seasonal["wape"] == str(Decimal(1764) / (actual + 1680))
    assert seasonal["bias"] == str(Decimal(-1764) / (actual + 1680))


def test_mase_scale_can_change_between_origins() -> None:
    result = evaluate(history([0] * 56 + list(range(1, 92))))
    for metric in result["metrics"].values():
        assert metric["mase"] is not None
        assert metric["mase_skipped_item_origins"] == 1
        assert metric["mase_predictions"] == 154


def test_items_must_share_date_range() -> None:
    first = history([1] * 148)["dish"]
    second = history([2] * 148)["dish"][1:]
    with pytest.raises(ValueError, match="same continuous date range"):
        evaluate({"first": first, "second": second})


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
