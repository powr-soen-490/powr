# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Training data is built from confirmed imported POS sales."""

from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.modules.forecasting.service import (
    backtest_models,
    get_training_data,
    get_training_features,
)
from tests.integration.helpers import add_restaurant

TOAST = "TOAST"
NOV_1 = date(2026, 11, 1)
NOV_2 = date(2026, 11, 2)
NOV_3 = date(2026, 11, 3)
OCT_1 = date(2026, 10, 1)


@pytest.fixture
def db(migrated_engine: Engine) -> Iterator[Session]:
    with Session(migrated_engine) as session:
        yield session


def add_item(
    db: Session,
    restaurant_id: UUID,
    item_id: str,
    *,
    active: bool = True,
    mock: bool = False,
    price: Decimal | None = None,
) -> None:
    db.execute(
        text("""
            INSERT INTO menu_items (
                restaurant_id, provider, pos_item_id, name, price, currency, is_active, is_mock
            ) VALUES (
                :restaurant_id, :provider, :item_id, :item_id, :price, 'USD', :active, :mock
            )
        """),
        {
            "restaurant_id": restaurant_id,
            "provider": TOAST,
            "item_id": item_id,
            "active": active,
            "mock": mock,
            "price": price,
        },
    )


def add_import_coverage(
    db: Session, restaurant_id: UUID, start_date: date, last_completed_date: date
) -> None:
    db.execute(
        text("""
            INSERT INTO sync_jobs (
                restaurant_id, provider, status, start_date, end_date, last_completed_date
            ) VALUES (:restaurant_id, :provider, 'failed', :start_date, :end_date, :last_day)
        """),
        {
            "restaurant_id": restaurant_id,
            "provider": TOAST,
            "start_date": start_date,
            "end_date": last_completed_date,
            "last_day": last_completed_date,
        },
    )


def add_sale(
    db: Session,
    restaurant_id: UUID,
    item_id: str,
    business_date: date,
    quantity: Decimal,
    *,
    voided: bool = False,
    mock: bool = False,
) -> None:
    order_id = uuid4()
    db.execute(
        text("""
            INSERT INTO sales_orders (
                id, restaurant_id, provider, pos_order_id, business_date, opened_at, is_mock
            ) VALUES (
                :id, :restaurant_id, :provider, :pos_order_id, :business_date, now(), :mock
            )
        """),
        {
            "id": order_id,
            "restaurant_id": restaurant_id,
            "provider": TOAST,
            "pos_order_id": str(order_id),
            "business_date": business_date,
            "mock": mock,
        },
    )
    db.execute(
        text("""
            INSERT INTO sales_order_lines (
                restaurant_id, sales_order_id, pos_line_id, pos_item_id, item_name,
                quantity, business_date, is_voided
            ) VALUES (
                :restaurant_id, :order_id, :line_id, :item_id, :item_id,
                :quantity, :business_date, :voided
            )
        """),
        {
            "restaurant_id": restaurant_id,
            "order_id": order_id,
            "line_id": str(uuid4()),
            "item_id": item_id,
            "quantity": quantity,
            "business_date": business_date,
            "voided": voided,
        },
    )


def test_training_data_uses_imported_sales_and_confirmed_days(db: Session) -> None:
    restaurant_id = add_restaurant(db)
    other_restaurant_id = add_restaurant(db, "Other Grill")
    add_import_coverage(db, restaurant_id, NOV_1, NOV_3)
    add_import_coverage(db, other_restaurant_id, NOV_1, NOV_3)
    add_item(db, restaurant_id, "active")
    add_item(db, restaurant_id, "new")
    add_item(db, restaurant_id, "inactive", active=False)
    add_item(db, restaurant_id, "mock-item", mock=True)
    add_item(db, other_restaurant_id, "active")

    add_sale(db, restaurant_id, "active", NOV_1, Decimal("2"))
    add_sale(db, restaurant_id, "active", NOV_3, Decimal("4"))
    add_sale(db, restaurant_id, "active", NOV_3, Decimal("99"), voided=True)
    add_sale(db, restaurant_id, "active", NOV_3, Decimal("88"), mock=True)
    add_sale(db, restaurant_id, "new", NOV_3, Decimal("3"))
    add_sale(db, restaurant_id, "inactive", NOV_1, Decimal("7"))
    add_sale(db, restaurant_id, "mock-item", NOV_1, Decimal("6"))
    add_sale(db, other_restaurant_id, "active", NOV_1, Decimal("100"))
    db.commit()

    rows = get_training_data(
        db,
        restaurant_id=restaurant_id,
        provider=TOAST,
        start_date=NOV_1,
        end_date=NOV_3,
    )

    assert [(row.item_id, row.item_name, row.business_date, row.quantity) for row in rows] == [
        ("active", "active", NOV_1, Decimal("2")),
        ("active", "active", NOV_2, Decimal("0")),
        ("active", "active", NOV_3, Decimal("4")),
        ("new", "new", NOV_3, Decimal("3")),
    ]


def test_training_data_does_not_fill_days_outside_import_coverage(db: Session) -> None:
    restaurant_id = add_restaurant(db)
    add_import_coverage(db, restaurant_id, NOV_1, NOV_1)
    add_import_coverage(db, restaurant_id, NOV_3, NOV_3)
    add_item(db, restaurant_id, "dish")
    add_sale(db, restaurant_id, "dish", NOV_1, Decimal("1"))
    add_sale(db, restaurant_id, "dish", NOV_3, Decimal("3"))
    db.commit()

    rows = get_training_data(
        db,
        restaurant_id=restaurant_id,
        provider=TOAST,
        start_date=NOV_1,
        end_date=NOV_3,
    )

    assert [(row.business_date, row.quantity) for row in rows] == [
        (NOV_1, Decimal("1")),
        (NOV_3, Decimal("3")),
    ]


def test_training_data_rejects_an_invalid_date_range(db: Session) -> None:
    with pytest.raises(ValueError, match="start date"):
        get_training_data(
            db,
            restaurant_id=uuid4(),
            provider=TOAST,
            start_date=NOV_3,
            end_date=NOV_1,
        )


def test_training_features_include_pre_window_history_and_current_menu_price(db: Session) -> None:
    restaurant_id = add_restaurant(db)
    add_import_coverage(db, restaurant_id, OCT_1, OCT_1)
    add_import_coverage(db, restaurant_id, NOV_1, NOV_3)
    add_item(db, restaurant_id, "dish", price=Decimal("12.50"))
    add_sale(db, restaurant_id, "dish", OCT_1, Decimal("2"))
    add_sale(db, restaurant_id, "dish", NOV_3, Decimal("4"))
    db.commit()

    rows = get_training_features(
        db,
        restaurant_id=restaurant_id,
        provider=TOAST,
        start_date=NOV_3,
        end_date=NOV_3,
    )

    assert len(rows) == 1
    assert rows[0].target == Decimal("4")
    assert rows[0].features["lag_1"] == Decimal("0")
    assert rows[0].features["lag_7"] is None
    assert rows[0].features["price"] == Decimal("12.50")


def test_backtest_runs_on_imported_sales_of_one_restaurant(db: Session) -> None:
    restaurant_id = add_restaurant(db)
    other_restaurant_id = add_restaurant(db, "Other Grill")
    first_day = date(2026, 8, 1)
    last_day = first_day + timedelta(days=79)
    add_import_coverage(db, restaurant_id, first_day, last_day)
    add_item(db, restaurant_id, "dish", price=Decimal("9.95"))
    add_item(db, other_restaurant_id, "dish")
    for offset in range(80):
        day = first_day + timedelta(days=offset)
        add_sale(db, restaurant_id, "dish", day, Decimal(offset % 7 + 1))
    add_sale(db, other_restaurant_id, "dish", last_day, Decimal("500"))
    db.commit()

    result = backtest_models(
        db,
        restaurant_id=restaurant_id,
        provider=TOAST,
        start_date=first_day,
        end_date=last_day,
        origins=1,
        num_boost_round=2,
    )

    assert result.origins[0].first_forecast_date == last_day - timedelta(days=13)
    assert result.model.predictions == 14
    assert result.seasonal_naive.wape == Decimal(0)  # the weekly pattern repeats exactly
