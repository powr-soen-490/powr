# Source-File AI Declaration
# AI contribution: 50% or more AI-generated

from collections.abc import Iterator
from decimal import Decimal
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import CurrentUser, get_current_user
from app.core.database import get_db
from app.modules.vendors import repository, service
from app.modules.vendors.models import Vendor, VendorItem

RESTAURANT_A = uuid4()
USER_A = CurrentUser(uuid4(), "marco@mykonos.test", RESTAURANT_A, "Mykonos Grill", "owner")


def _fake_db() -> MagicMock:
    return MagicMock()


def _sample_vendor(restaurant_id: UUID = RESTAURANT_A) -> Vendor:
    return Vendor(
        id=uuid4(),
        restaurant_id=restaurant_id,
        name="FreshCo Produce",
        contact_email="orders@freshco.test",
        contact_phone="305-555-0100",
        delivery_weekdays=(0, 3),
        order_cutoff_time="14:00",
        order_minimum_amount=Decimal("100.00"),
        source="manual",
    )


def _sample_item(vendor_id: UUID, ingredient_id: UUID, is_preferred: bool = False) -> VendorItem:
    return VendorItem(
        id=uuid4(),
        restaurant_id=RESTAURANT_A,
        vendor_id=vendor_id,
        ingredient_id=ingredient_id,
        pack_description="Case of 10 lb",
        pack_size_base_unit=Decimal("4535.92"),
        price_per_pack=Decimal("24.50"),
        is_preferred=is_preferred,
    )


@pytest.fixture
def client(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setattr("app.core.feature_flags.is_feature_enabled", lambda _flag, _settings: True)
    app.dependency_overrides[get_db] = _fake_db
    app.dependency_overrides[get_current_user] = lambda: USER_A
    with TestClient(app) as test_client:
        yield test_client


# ---------------------------------------------------------------------------
# Service validation & logic tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "days", "minimum"),
    [
        ("   ", [0], Decimal("50")),
        ("FreshCo", [], Decimal("50")),
        ("FreshCo", [7], Decimal("50")),
        ("FreshCo", [0], Decimal("-1")),
    ],
)
def test_create_vendor_validation_errors(name: str, days: list[int], minimum: Decimal) -> None:
    db = _fake_db()
    with pytest.raises(service.VendorValidationError):
        service.create_vendor(
            db,
            restaurant_id=RESTAURANT_A,
            name=name,
            contact_email=None,
            contact_phone=None,
            delivery_weekdays=days,
            order_cutoff_time=None,
            order_minimum_amount=minimum,
        )
    db.commit.assert_not_called()


def test_create_vendor_commits(monkeypatch: pytest.MonkeyPatch) -> None:
    db = _fake_db()
    expected = _sample_vendor()
    monkeypatch.setattr(repository, "insert_vendor", lambda *_a, **_k: expected)

    result = service.create_vendor(
        db,
        restaurant_id=RESTAURANT_A,
        name="FreshCo Produce",
        contact_email="orders@freshco.test",
        contact_phone="305-555-0100",
        delivery_weekdays=[0, 3],
        order_cutoff_time="14:00",
        order_minimum_amount=Decimal("100.00"),
    )

    assert result == expected
    db.commit.assert_called_once()


@pytest.mark.parametrize(
    ("pack_size", "price"),
    [
        (Decimal("0"), Decimal("10.00")),
        (Decimal("-5"), Decimal("10.00")),
        (Decimal("100"), Decimal("-0.01")),
    ],
)
def test_create_vendor_item_validation(pack_size: Decimal, price: Decimal) -> None:
    db = _fake_db()
    with pytest.raises(service.VendorValidationError):
        service.create_vendor_item(
            db,
            restaurant_id=RESTAURANT_A,
            vendor_id=uuid4(),
            ingredient_id=uuid4(),
            pack_description="Bag",
            pack_size_base_unit=pack_size,
            price_per_pack=price,
            is_preferred=False,
        )


def test_set_preferred_vendor_item(monkeypatch: pytest.MonkeyPatch) -> None:
    db = _fake_db()
    monkeypatch.setattr(repository, "set_preferred_vendor_item", lambda *_a, **_k: True)
    service.set_preferred_vendor_item(db, RESTAURANT_A, uuid4(), uuid4())
    db.commit.assert_called_once()

    db2 = _fake_db()
    monkeypatch.setattr(repository, "set_preferred_vendor_item", lambda *_a, **_k: False)
    with pytest.raises(service.VendorItemNotFoundError):
        service.set_preferred_vendor_item(db2, RESTAURANT_A, uuid4(), uuid4())
    db2.rollback.assert_called_once()


def test_csv_import_reports_bad_rows_and_imports_valid(monkeypatch: pytest.MonkeyPatch) -> None:
    db = _fake_db()
    vendor_id = uuid4()
    tomato_id = uuid4()
    captured: list[dict[str, object]] = []

    def fake_bulk_insert(
        _db: object, _rid: UUID, rows: list[dict[str, object]]
    ) -> list[VendorItem]:
        captured.extend(rows)
        return [_sample_item(vendor_id, tomato_id)]

    monkeypatch.setattr(repository, "bulk_insert_vendor_items", fake_bulk_insert)

    csv_text = (
        "vendor_name,ingredient_id,pack_description,pack_size_base_unit,price_per_pack,is_preferred\n"
        f"FreshCo,{tomato_id},Case 10 lb,4535.92,24.50,true\n"
        f"FreshCo,{tomato_id},Bad Row,-5,12.00,false\n"
    )
    result = service.import_vendor_items_csv(db, RESTAURANT_A, vendor_id, csv_text)

    assert result.imported_count == 1
    assert len(captured) == 1
    assert captured[0]["is_preferred"] is True
    assert len(result.rejected_rows) == 1
    assert result.rejected_rows[0].row_number == 3
    assert "pack_size_base_unit" in result.rejected_rows[0].reason
    db.commit.assert_called_once()


def test_csv_import_missing_columns() -> None:
    db = _fake_db()
    with pytest.raises(service.VendorValidationError, match="missing required columns"):
        service.import_vendor_items_csv(db, RESTAURANT_A, uuid4(), "vendor_name,pack_description\n")


# ---------------------------------------------------------------------------
# Router & tenant-scoping tests
# ---------------------------------------------------------------------------


def test_router_list_and_create_vendor(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    vendor = _sample_vendor()
    seen_restaurant_ids: list[UUID] = []

    def fake_list(_db: object, rid: UUID) -> list[Vendor]:
        seen_restaurant_ids.append(rid)
        return [vendor]

    monkeypatch.setattr(service, "list_vendors", fake_list)
    resp = client.get("/api/vendors")
    assert resp.status_code == 200
    assert seen_restaurant_ids == [RESTAURANT_A]
    assert resp.json()[0]["name"] == "FreshCo Produce"

    monkeypatch.setattr(service, "create_vendor", lambda *_a, **_k: vendor)
    post_resp = client.post(
        "/api/vendors",
        json={
            "name": "FreshCo Produce",
            "delivery_weekdays": [0, 3],
            "order_cutoff_time": "14:00",
            "order_minimum_amount": "100.00",
        },
    )
    assert post_resp.status_code == 201
    assert post_resp.json()["id"] == str(vendor.id)


def test_router_set_preferred_and_csv_import(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ing_id = uuid4()
    item_id = uuid4()
    vendor_id = uuid4()

    monkeypatch.setattr(service, "set_preferred_vendor_item", lambda *_a, **_k: None)
    pref_resp = client.put(
        f"/api/vendors/ingredients/{ing_id}/preferred",
        json={"vendor_item_id": str(item_id)},
    )
    assert pref_resp.status_code == 204

    fake_result = service.CsvImportResult(
        imported_count=1,
        rejected_rows=[
            service.RejectedRow(row_number=3, reason="pack_size_base_unit must be > 0", raw_data={})
        ],
    )
    monkeypatch.setattr(service, "import_vendor_items_csv", lambda *_a, **_k: fake_result)
    csv_resp = client.post(
        f"/api/vendors/{vendor_id}/items/import-csv",
        json={"csv_content": "vendor_name,ingredient_id\n"},
    )
    assert csv_resp.status_code == 200
    body = csv_resp.json()
    assert body["imported_count"] == 1
    assert body["rejected_rows"][0]["row_number"] == 3
