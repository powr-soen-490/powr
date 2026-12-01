# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Which marketplace price changes are shown (issue #186), without a database."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.modules.marketplace import price_service, repository
from app.modules.vendors import copy_service

RESTAURANT = uuid4()


def linked(price_seen: str | None, own: str = "27.80") -> copy_service.LinkedItem:
    return copy_service.LinkedItem(
        id=uuid4(),
        vendor_id=uuid4(),
        vendor_name="Aegean Imports Wholesale",
        marketplace_product_id=uuid4(),
        pack_description="2 kg tub",
        pack_size_base_unit=Decimal(2000),
        price_per_pack=Decimal(own),
        marketplace_price_seen=None if price_seen is None else Decimal(price_seen),
    )


def product(item: copy_service.LinkedItem, price: str) -> dict[str, Any]:
    return {
        "id": item.marketplace_product_id,
        "product_name": "Feta",
        "pack_description": "2 kg tub",
        "pack_size_base_unit": Decimal(2000),
        "price_per_pack": Decimal(price),
        "price_source": "Sample data",
        "price_updated_at": datetime(2026, 12, 1, tzinfo=UTC),
    }


def stub(
    monkeypatch: pytest.MonkeyPatch,
    items: list[copy_service.LinkedItem],
    products: dict[UUID, dict[str, Any]],
) -> None:
    monkeypatch.setattr(copy_service, "list_linked_items", lambda *_a, **_k: items)
    monkeypatch.setattr(repository, "get_products", lambda *_a: products)


def test_only_changes_since_the_price_seen_are_shown(monkeypatch: pytest.MonkeyPatch) -> None:
    unchanged = linked("27.80", own="25.00")  # own price differs, marketplace did not move
    changed = linked("27.80")
    never_seen = linked(None)
    removed = linked("27.80")  # its marketplace product is gone
    stub(
        monkeypatch,
        [unchanged, changed, never_seen, removed],
        {
            unchanged.marketplace_product_id: product(unchanged, "27.80"),
            changed.marketplace_product_id: product(changed, "30.00"),
            never_seen.marketplace_product_id: product(never_seen, "27.80"),
        },
    )
    changes = price_service.list_price_changes(None, RESTAURANT)  # type: ignore[arg-type]
    assert [c.vendor_item_id for c in changes] == [changed.id, never_seen.id]


def test_reviewing_an_item_without_a_change_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    item = linked("27.80")
    stub(monkeypatch, [item], {item.marketplace_product_id: product(item, "27.80")})
    saved: list[object] = []
    monkeypatch.setattr(copy_service, "take_marketplace_prices", lambda *a: saved.append(a))
    with pytest.raises(price_service.PriceChangeNotFoundError):
        price_service.update_prices(None, RESTAURANT, [item.id])  # type: ignore[arg-type]
    assert saved == []  # nothing is saved when one of the items has no change
