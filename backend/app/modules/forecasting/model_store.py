# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Turn trained dish models into bytes for forecast_models, and back (issue #164).

Boosters are saved in XGBoost's own UBJSON model format, never pickle: XGBoost documents
that format as loadable by later XGBoost versions, while a pickle holds Python objects tied to
one version and runs code when it is loaded. zlib cuts a 300-round booster from about 450 KB
to about 90 KB.
"""

import zlib
from dataclasses import dataclass

import xgboost as xgb

from app.modules.forecasting.model import DishQuantileModel

MODEL_FORMAT = "ubj"


@dataclass(frozen=True)
class StoredDishModel:
    item_id: str
    item_name: str
    feature_names: tuple[str, ...]
    low_confidence: bool
    p10: bytes | None
    p50: bytes | None
    p90: bytes | None


def dump(model: DishQuantileModel) -> StoredDishModel:
    """The model's three boosters as compressed bytes; none for a fallback dish."""
    return StoredDishModel(
        item_id=model.item_id,
        item_name=model.item_name,
        feature_names=model.feature_names,
        low_confidence=model.low_confidence,
        p10=_dump_booster(model.p10),
        p50=_dump_booster(model.p50),
        p90=_dump_booster(model.p90),
    )


def load(stored: StoredDishModel) -> DishQuantileModel:
    """Rebuild a model from saved bytes. Its forecasts match the original model's."""
    boosters = (stored.p10, stored.p50, stored.p90)
    if stored.low_confidence != all(booster is None for booster in boosters):
        raise ValueError(f"Saved boosters do not match item {stored.item_id!r}'s confidence.")
    return DishQuantileModel(
        item_id=stored.item_id,
        item_name=stored.item_name,
        feature_names=stored.feature_names,
        p10=_load_booster(stored.p10),
        p50=_load_booster(stored.p50),
        p90=_load_booster(stored.p90),
        low_confidence=stored.low_confidence,
    )


def _dump_booster(booster: xgb.Booster | None) -> bytes | None:
    if booster is None:
        return None
    return zlib.compress(bytes(booster.save_raw(raw_format=MODEL_FORMAT)), level=9)


def _load_booster(saved: bytes | None) -> xgb.Booster | None:
    if saved is None:
        return None
    booster = xgb.Booster()
    booster.load_model(bytearray(zlib.decompress(saved)))
    return booster
