# Source-File AI Declaration
# AI contribution: 50% or more AI-generated

from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.modules.vendors import repository, service
from app.modules.vendors.models import Vendor


def _seed_restaurant_and_ingredient(db: Session, name: str) -> tuple[UUID, UUID]:
    rest_id = db.execute(
        text("INSERT INTO restaurants (name) VALUES (:n) RETURNING id"),
        {"n": name},
    ).scalar_one()
    ing_id = db.execute(
        text(
            "INSERT INTO ingredients (restaurant_id, name, kind, base_unit)"
            " VALUES (:r, 'Tomatoes', 'mass', 'g') RETURNING id"
        ),
        {"r": rest_id},
    ).scalar_one()
    db.commit()
    return UUID(str(rest_id)), UUID(str(ing_id))


def test_vendor_crud_and_isolation(migrated_engine: Engine) -> None:
    with Session(migrated_engine) as db:
        rest_a, _ = _seed_restaurant_and_ingredient(db, "Mykonos A")
        rest_b, _ = _seed_restaurant_and_ingredient(db, "Mykonos B")

        v1 = repository.insert_vendor(
            db,
            restaurant_id=rest_a,
            name="FreshCo",
            contact_email="a@fresh.test",
            contact_phone="305-555-0100",
            delivery_weekdays=[0, 3],
            order_cutoff_time="14:00",
            order_minimum_amount=Decimal("100.00"),
        )
        db.commit()

        assert [v.name for v in repository.list_vendors(db, rest_a)] == ["FreshCo"]
        assert repository.list_vendors(db, rest_b) == []
        assert repository.get_vendor(db, rest_b, v1.id) is None

        updated = repository.update_vendor(
            db,
            restaurant_id=rest_a,
            vendor_id=v1.id,
            name="FreshCo Updated",
            contact_email=None,
            contact_phone=None,
            delivery_weekdays=[0, 2, 4],
            order_cutoff_time="15:00",
            order_minimum_amount=Decimal("50.00"),
        )
        assert updated is not None and updated.name == "FreshCo Updated"
        assert repository.delete_vendor(db, rest_a, v1.id)
        db.commit()


def test_vendor_items_and_preferred_uniqueness(migrated_engine: Engine) -> None:
    with Session(migrated_engine) as db:
        rest_a, ing_a = _seed_restaurant_and_ingredient(db, "Mykonos A")
        rest_b, _ = _seed_restaurant_and_ingredient(db, "Mykonos B")
        v1 = repository.insert_vendor(
            db,
            restaurant_id=rest_a,
            name="FreshCo",
            contact_email=None,
            contact_phone=None,
            delivery_weekdays=[0],
            order_cutoff_time=None,
            order_minimum_amount=None,
        )
        v2 = repository.insert_vendor(
            db,
            restaurant_id=rest_a,
            name="AltFarm",
            contact_email=None,
            contact_phone=None,
            delivery_weekdays=[1],
            order_cutoff_time=None,
            order_minimum_amount=None,
            source="marketplace",
        )
        items = repository.bulk_upsert_vendor_items(
            db,
            rest_a,
            [
                {
                    "vendor_id": v1.id,
                    "ingredient_id": ing_a,
                    "pack_description": "10 lb box",
                    "pack_size_base_unit": Decimal("4535.92"),
                    "price_per_pack": Decimal("24.50"),
                    "is_preferred": True,
                },
                {
                    "vendor_id": v2.id,
                    "ingredient_id": ing_a,
                    "pack_description": "5 lb bag",
                    "pack_size_base_unit": Decimal("2267.96"),
                    "price_per_pack": Decimal("13.00"),
                    "is_preferred": False,
                },
            ],
        )
        db.commit()

        assert len(repository.list_vendor_items(db, rest_a)) == 2
        assert len(repository.list_vendor_items(db, rest_a, vendor_id=v1.id)) == 1
        assert repository.get_vendor_item(db, rest_b, items[0].id) is None

        assert repository.set_preferred_vendor_item(db, rest_a, ing_a, items[1].id)
        db.commit()
        refreshed_0 = repository.get_vendor_item(db, rest_a, items[0].id)
        refreshed_1 = repository.get_vendor_item(db, rest_a, items[1].id)
        assert refreshed_0 is not None and refreshed_0.is_preferred is False
        assert refreshed_1 is not None and refreshed_1.is_preferred is True

        upd = repository.update_vendor_item(
            db,
            restaurant_id=rest_a,
            item_id=items[0].id,
            pack_description="12 lb box",
            pack_size_base_unit=Decimal("5443.10"),
            price_per_pack=Decimal("28.00"),
        )
        assert upd is not None and upd.pack_description == "12 lb box"
        assert repository.delete_vendor_item(db, rest_a, items[0].id)
        db.commit()


def test_cross_tenant_vendor_item_rejected(migrated_engine: Engine) -> None:
    with Session(migrated_engine) as db:
        rest_a, _ing_a = _seed_restaurant_and_ingredient(db, "Mykonos A")
        rest_b, ing_b = _seed_restaurant_and_ingredient(db, "Mykonos B")
        v_a = repository.insert_vendor(
            db,
            restaurant_id=rest_a,
            name="FreshCo",
            contact_email=None,
            contact_phone=None,
            delivery_weekdays=[0],
            order_cutoff_time=None,
            order_minimum_amount=None,
        )
        v_b = repository.insert_vendor(
            db,
            restaurant_id=rest_b,
            name="OtherVendor",
            contact_email=None,
            contact_phone=None,
            delivery_weekdays=[0],
            order_cutoff_time=None,
            order_minimum_amount=None,
        )
        db.commit()

        # Restaurant A cannot attach items to Restaurant B's vendor or ingredient.
        with pytest.raises(service.VendorNotFoundError):
            service.create_vendor_item(
                db,
                restaurant_id=rest_a,
                vendor_id=v_b.id,
                ingredient_id=ing_b,
                pack_description="Case",
                pack_size_base_unit=Decimal("100"),
                price_per_pack=Decimal("10.00"),
                is_preferred=False,
            )
        with pytest.raises(service.VendorNotFoundError):
            service.create_vendor_item(
                db,
                restaurant_id=rest_a,
                vendor_id=v_a.id,
                ingredient_id=ing_b,
                pack_description="Case",
                pack_size_base_unit=Decimal("100"),
                price_per_pack=Decimal("10.00"),
                is_preferred=False,
            )


def test_csv_import_rejects_foreign_ingredient(migrated_engine: Engine) -> None:
    with Session(migrated_engine) as db:
        rest_a, ing_a = _seed_restaurant_and_ingredient(db, "Mykonos A")
        _rest_b, ing_b = _seed_restaurant_and_ingredient(db, "Mykonos B")
        v_a = repository.insert_vendor(
            db,
            restaurant_id=rest_a,
            name="FreshCo",
            contact_email=None,
            contact_phone=None,
            delivery_weekdays=[0],
            order_cutoff_time=None,
            order_minimum_amount=None,
        )
        db.commit()

        csv_text = (
            "ingredient_id,pack_description,pack_size_base_unit,price_per_pack\n"
            f"{ing_a},Good,100,10.00\n"
            f"{ing_b},Foreign,100,10.00\n"
        )
        res = service.import_vendor_items_csv(db, rest_a, v_a.id, csv_text)
        assert res.imported_count == 1
        assert len(res.rejected_rows) == 1
        assert res.rejected_rows[0].row_number == 3


def _insert_test_vendor(db: Session, rest_id: UUID, name: str) -> Vendor:
    return repository.insert_vendor(
        db,
        restaurant_id=rest_id,
        name=name,
        contact_email=None,
        contact_phone=None,
        delivery_weekdays=[0],
        order_cutoff_time=None,
        order_minimum_amount=None,
    )


def test_csv_reimport_is_idempotent_and_switches_preferred(migrated_engine: Engine) -> None:
    with Session(migrated_engine) as db:
        rest_a, ing_a = _seed_restaurant_and_ingredient(db, "Mykonos A")
        v1 = _insert_test_vendor(db, rest_a, "FreshCo")
        v2 = _insert_test_vendor(db, rest_a, "AltFarm")
        db.commit()

        csv_v1 = (
            "ingredient_id,pack_description,pack_size_base_unit,price_per_pack,is_preferred\n"
            f"{ing_a},10 lb box,4535.92,24.50,true\n"
        )
        assert service.import_vendor_items_csv(db, rest_a, v1.id, csv_v1).imported_count == 1

        # Re-importing the same CSV (e.g. after fixing another bad row) updates in place, no 409.
        csv_v1_updated = (
            "ingredient_id,pack_description,pack_size_base_unit,price_per_pack,is_preferred\n"
            f"{ing_a},10 lb box updated,4535.92,25.00,true\n"
        )
        assert (
            service.import_vendor_items_csv(db, rest_a, v1.id, csv_v1_updated).imported_count == 1
        )
        v1_items = repository.list_vendor_items(db, rest_a, vendor_id=v1.id)
        assert len(v1_items) == 1
        assert v1_items[0].price_per_pack == Decimal("25.00")

        # Another vendor importing preferred=true switches preferred cleanly without 409.
        csv_v2 = (
            "ingredient_id,pack_description,pack_size_base_unit,price_per_pack,is_preferred\n"
            f"{ing_a},5 lb bag,2267.96,12.00,true\n"
        )
        assert service.import_vendor_items_csv(db, rest_a, v2.id, csv_v2).imported_count == 1
        assert repository.list_vendor_items(db, rest_a, vendor_id=v1.id)[0].is_preferred is False
        assert repository.list_vendor_items(db, rest_a, vendor_id=v2.id)[0].is_preferred is True
