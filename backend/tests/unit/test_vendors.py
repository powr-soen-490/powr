# Source-File AI Declaration
# AI contribution: 50% or more AI-generated

from collections.abc import Iterator
from decimal import Decimal
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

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
# Service validation & CRUD tests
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


def test_vendor_crud_service(monkeypatch: pytest.MonkeyPatch) -> None:
    db = _fake_db()
    expected = _sample_vendor()
    monkeypatch.setattr(repository, "insert_vendor", lambda *_a, **_k: expected)
    assert (
        service.create_vendor(
            db,
            restaurant_id=RESTAURANT_A,
            name="FreshCo Produce",
            contact_email="orders@freshco.test",
            contact_phone="305-555-0100",
            delivery_weekdays=[0, 3],
            order_cutoff_time="14:00",
            order_minimum_amount=Decimal("100.00"),
        )
        == expected
    )
    db.commit.assert_called_once()

    monkeypatch.setattr(repository, "get_vendor", lambda *_a, **_k: expected)
    assert service.get_vendor(db, RESTAURANT_A, expected.id) == expected

    monkeypatch.setattr(repository, "get_vendor", lambda *_a, **_k: None)
    with pytest.raises(service.VendorNotFoundError):
        service.get_vendor(db, RESTAURANT_A, expected.id)

    monkeypatch.setattr(repository, "update_vendor", lambda *_a, **_k: expected)
    assert (
        service.update_vendor(
            db,
            restaurant_id=RESTAURANT_A,
            vendor_id=expected.id,
            name="FreshCo",
            contact_email=None,
            contact_phone=None,
            delivery_weekdays=[1],
            order_cutoff_time=None,
            order_minimum_amount=None,
        )
        == expected
    )

    monkeypatch.setattr(repository, "update_vendor", lambda *_a, **_k: None)
    with pytest.raises(service.VendorNotFoundError):
        service.update_vendor(
            db,
            restaurant_id=RESTAURANT_A,
            vendor_id=expected.id,
            name="FreshCo",
            contact_email=None,
            contact_phone=None,
            delivery_weekdays=[1],
            order_cutoff_time=None,
            order_minimum_amount=None,
        )

    monkeypatch.setattr(repository, "delete_vendor", lambda *_a, **_k: True)
    service.delete_vendor(db, RESTAURANT_A, expected.id)

    monkeypatch.setattr(repository, "delete_vendor", lambda *_a, **_k: False)
    with pytest.raises(service.VendorNotFoundError):
        service.delete_vendor(db, RESTAURANT_A, expected.id)


def test_vendor_storage_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    db = _fake_db()
    err = SQLAlchemyError("boom")

    def raise_db(*_a: object, **_k: object) -> None:
        raise err

    monkeypatch.setattr(repository, "insert_vendor", raise_db)
    with pytest.raises(service.VendorStorageError):
        service.create_vendor(
            db,
            restaurant_id=RESTAURANT_A,
            name="FreshCo",
            contact_email=None,
            contact_phone=None,
            delivery_weekdays=[0],
            order_cutoff_time=None,
            order_minimum_amount=None,
        )

    monkeypatch.setattr(repository, "update_vendor", raise_db)
    with pytest.raises(service.VendorStorageError):
        service.update_vendor(
            db,
            restaurant_id=RESTAURANT_A,
            vendor_id=uuid4(),
            name="FreshCo",
            contact_email=None,
            contact_phone=None,
            delivery_weekdays=[0],
            order_cutoff_time=None,
            order_minimum_amount=None,
        )

    monkeypatch.setattr(repository, "delete_vendor", raise_db)
    with pytest.raises(service.VendorStorageError):
        service.delete_vendor(db, RESTAURANT_A, uuid4())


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


def test_vendor_item_crud_and_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    db = _fake_db()
    vid, iid = uuid4(), uuid4()
    item = _sample_item(vid, iid)

    monkeypatch.setattr(repository, "list_vendor_items", lambda *_a, **_k: [item])
    assert service.list_vendor_items(db, RESTAURANT_A, vendor_id=vid) == [item]

    monkeypatch.setattr(repository, "get_vendor_item", lambda *_a, **_k: item)
    assert service.get_vendor_item(db, RESTAURANT_A, item.id) == item

    monkeypatch.setattr(repository, "get_vendor_item", lambda *_a, **_k: None)
    with pytest.raises(service.VendorItemNotFoundError):
        service.get_vendor_item(db, RESTAURANT_A, item.id)

    monkeypatch.setattr(repository, "insert_vendor_item", lambda *_a, **_k: item)
    assert (
        service.create_vendor_item(
            db,
            restaurant_id=RESTAURANT_A,
            vendor_id=vid,
            ingredient_id=iid,
            pack_description="Case",
            pack_size_base_unit=Decimal("10"),
            price_per_pack=Decimal("5.00"),
            is_preferred=False,
        )
        == item
    )

    def raise_integrity(*_a: object, **_k: object) -> None:
        raise IntegrityError("stmt", {}, Exception("uq"))

    monkeypatch.setattr(repository, "insert_vendor_item", raise_integrity)
    with pytest.raises(service.VendorConflictError):
        service.create_vendor_item(
            db,
            restaurant_id=RESTAURANT_A,
            vendor_id=vid,
            ingredient_id=iid,
            pack_description="Case",
            pack_size_base_unit=Decimal("10"),
            price_per_pack=Decimal("5.00"),
            is_preferred=True,
        )

    monkeypatch.setattr(repository, "update_vendor_item", lambda *_a, **_k: item)
    assert (
        service.update_vendor_item(
            db,
            restaurant_id=RESTAURANT_A,
            item_id=item.id,
            pack_description="Case",
            pack_size_base_unit=Decimal("10"),
            price_per_pack=Decimal("5.00"),
        )
        == item
    )

    monkeypatch.setattr(repository, "update_vendor_item", lambda *_a, **_k: None)
    with pytest.raises(service.VendorItemNotFoundError):
        service.update_vendor_item(
            db,
            restaurant_id=RESTAURANT_A,
            item_id=item.id,
            pack_description="Case",
            pack_size_base_unit=Decimal("10"),
            price_per_pack=Decimal("5.00"),
        )

    monkeypatch.setattr(repository, "delete_vendor_item", lambda *_a, **_k: True)
    service.delete_vendor_item(db, RESTAURANT_A, item.id)

    monkeypatch.setattr(repository, "delete_vendor_item", lambda *_a, **_k: False)
    with pytest.raises(service.VendorItemNotFoundError):
        service.delete_vendor_item(db, RESTAURANT_A, item.id)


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


def test_csv_import_reports_all_bad_row_reasons(monkeypatch: pytest.MonkeyPatch) -> None:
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
        f"FreshCo,{tomato_id},,4535.92,12.00,false\n"
        f"FreshCo,{tomato_id},Bad size,abc,12.00,false\n"
        f"FreshCo,{tomato_id},Zero size,0,12.00,false\n"
        f"FreshCo,{tomato_id},Bad price,100,xyz,false\n"
        f"FreshCo,{tomato_id},Neg price,100,-1,false\n"
        "FreshCo,not-a-uuid,Valid fields,100,10.00,false\n"
    )
    result = service.import_vendor_items_csv(db, RESTAURANT_A, vendor_id, csv_text)

    assert result.imported_count == 1
    assert len(captured) == 1
    assert captured[0]["is_preferred"] is True
    assert [r.row_number for r in result.rejected_rows] == [3, 4, 5, 6, 7, 8]
    db.commit.assert_called_once()


def test_csv_import_empty_and_missing_columns() -> None:
    db = _fake_db()
    empty = service.import_vendor_items_csv(db, RESTAURANT_A, uuid4(), "")
    assert empty.imported_count == 0
    assert empty.rejected_rows == []

    with pytest.raises(service.VendorValidationError, match="missing required columns"):
        service.import_vendor_items_csv(db, RESTAURANT_A, uuid4(), "vendor_name,pack_description\n")


# ---------------------------------------------------------------------------
# Router & tenant-scoping tests
# ---------------------------------------------------------------------------


def test_router_vendor_crud(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    vendor = _sample_vendor()
    seen_restaurant_ids: list[UUID] = []

    def fake_list(_db: object, rid: UUID) -> list[Vendor]:
        seen_restaurant_ids.append(rid)
        return [vendor]

    monkeypatch.setattr(service, "list_vendors", fake_list)
    resp = client.get("/api/vendors")
    assert resp.status_code == 200
    assert seen_restaurant_ids == [RESTAURANT_A]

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

    monkeypatch.setattr(service, "get_vendor", lambda *_a, **_k: vendor)
    assert client.get(f"/api/vendors/{vendor.id}").status_code == 200

    monkeypatch.setattr(service, "update_vendor", lambda *_a, **_k: vendor)
    put_resp = client.put(
        f"/api/vendors/{vendor.id}",
        json={"name": "FreshCo", "delivery_weekdays": [0]},
    )
    assert put_resp.status_code == 200

    monkeypatch.setattr(service, "delete_vendor", lambda *_a, **_k: None)
    assert client.delete(f"/api/vendors/{vendor.id}").status_code == 204


def test_router_items_preferred_and_errors(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    vid, iid = uuid4(), uuid4()
    item = _sample_item(vid, iid)

    monkeypatch.setattr(service, "list_vendor_items", lambda *_a, **_k: [item])
    assert client.get(f"/api/vendors/{vid}/items").status_code == 200

    monkeypatch.setattr(service, "create_vendor_item", lambda *_a, **_k: item)
    assert (
        client.post(
            f"/api/vendors/{vid}/items",
            json={
                "ingredient_id": str(iid),
                "pack_description": "Case",
                "pack_size_base_unit": "100",
                "price_per_pack": "12.50",
            },
        ).status_code
        == 201
    )

    monkeypatch.setattr(service, "update_vendor_item", lambda *_a, **_k: item)
    assert (
        client.put(
            f"/api/vendors/items/{item.id}",
            json={
                "pack_description": "Case",
                "pack_size_base_unit": "100",
                "price_per_pack": "14.00",
            },
        ).status_code
        == 200
    )

    monkeypatch.setattr(service, "delete_vendor_item", lambda *_a, **_k: None)
    assert client.delete(f"/api/vendors/items/{item.id}").status_code == 204

    monkeypatch.setattr(service, "set_preferred_vendor_item", lambda *_a, **_k: None)
    assert (
        client.put(
            f"/api/vendors/ingredients/{iid}/preferred",
            json={"vendor_item_id": str(item.id)},
        ).status_code
        == 204
    )

    for exc, code in [
        (service.VendorNotFoundError("missing"), 404),
        (service.VendorValidationError("bad"), 422),
        (service.VendorConflictError("dup"), 409),
        (service.VendorStorageError("db"), 500),
    ]:

        def raise_exc(*_a: object, _e: Exception = exc, **_k: object) -> None:
            raise _e

        monkeypatch.setattr(service, "get_vendor", raise_exc)
        assert client.get(f"/api/vendors/{vid}").status_code == code


def test_router_csv_import(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    vendor_id = uuid4()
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
