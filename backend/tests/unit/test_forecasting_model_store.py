# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Saved dish models load back and forecast exactly like the originals (issue #164)."""

import zlib
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.modules.forecasting import model_store
from app.modules.forecasting.features import build_training_features
from app.modules.forecasting.model import (
    MIN_XGBOOST_HISTORY_DAYS,
    forecast_from_models,
    train_and_forecast,
    train_dish_models,
)
from app.modules.forecasting.repository import DailyDishSales

START = date(2026, 1, 1)
DAYS = 70
ORIGIN = START + timedelta(days=DAYS)


def history() -> list[DailyDishSales]:
    """A dish with ten weeks of sales and a dish with only four."""
    return [
        DailyDishSales(
            item_id=item_id,
            item_name=f"Dish {item_id}",
            business_date=START + timedelta(days=index),
            quantity=Decimal(str(index % 7 + 2)),
            price=Decimal("10.00"),
        )
        for item_id, first_day in (("long", 0), ("short", DAYS - 28))
        for index in range(first_day, DAYS)
    ]


def test_a_saved_model_forecasts_exactly_like_the_original() -> None:
    models = train_dish_models(build_training_features(history()), num_boost_round=20)

    loaded = {item: model_store.load(model_store.dump(model)) for item, model in models.items()}

    assert loaded["long"].feature_names == models["long"].feature_names
    assert loaded["short"].low_confidence is True
    original = forecast_from_models(models, history(), origin=ORIGIN)
    again = forecast_from_models(loaded, history(), origin=ORIGIN)
    assert again.forecasts == original.forecasts


def test_boosters_are_saved_compressed_in_xgboost_format_and_fallbacks_have_none() -> None:
    models = train_dish_models(build_training_features(history()), num_boost_round=20)

    stored = model_store.dump(models["long"])
    fallback = model_store.dump(models["short"])

    assert stored.p50 is not None
    raw = zlib.decompress(stored.p50)
    assert len(stored.p50) < len(raw)
    assert raw[:1] == b"{"  # UBJSON objects start like JSON ones, unlike a pickle
    assert (fallback.p10, fallback.p50, fallback.p90) == (None, None, None)


def test_a_saved_model_whose_boosters_do_not_match_its_confidence_is_refused() -> None:
    models = train_dish_models(build_training_features(history()), num_boost_round=2)
    stored = model_store.dump(models["long"])

    with pytest.raises(ValueError, match="do not match"):
        model_store.load(replace(stored, low_confidence=True))


def test_training_and_forecasting_is_forecasting_from_freshly_trained_models() -> None:
    sales = history()
    features = build_training_features(sales)

    trained = train_and_forecast(sales, features, training_start=START, origin=ORIGIN)
    models = train_dish_models(
        [row for row in features if row.business_date < ORIGIN], num_boost_round=300
    )

    assert len(sales) > MIN_XGBOOST_HISTORY_DAYS
    assert forecast_from_models(models, sales, origin=ORIGIN).forecasts == trained.forecasts
