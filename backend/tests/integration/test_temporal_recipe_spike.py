# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Spike #172: isolated PostgreSQL temporal recipe versioning prototype and migration test.

Demonstrates closing the previous [effective_from, effective_to) interval and opening a new
version using PostgreSQL ``tstzrange`` + ``btree_gist`` ``EXCLUDE USING gist``, without
modifying production schemas in ``backend/db/``.
"""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import psycopg
import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

PROTOTYPE_DDL = """
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE IF NOT EXISTS spike_recipe_versions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    restaurant_id UUID NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    recipe_id UUID NOT NULL,
    effective_period TSTZRANGE NOT NULL,
    chicken_grams NUMERIC(12, 4) NOT NULL CHECK (chicken_grams > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_spike_recipe_versions_bounds CHECK (
        NOT isempty(effective_period)
        AND lower_inc(effective_period)
        AND NOT upper_inc(effective_period)
    ),
    CONSTRAINT ex_spike_recipe_versions_no_overlap EXCLUDE USING gist (
        restaurant_id WITH =,
        recipe_id WITH =,
        effective_period WITH &&
    ),
    FOREIGN KEY (recipe_id, restaurant_id)
        REFERENCES recipes (id, restaurant_id) ON DELETE CASCADE
);
"""


def apply_prototype_schema(engine: Engine) -> None:
    """Applies the isolated spike DDL idempotently using a raw driver connection."""
    connection = engine.raw_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(PROTOTYPE_DDL)
        connection.commit()
    finally:
        connection.close()


@pytest.fixture
def spike_db(migrated_engine: Engine) -> Iterator[Session]:
    apply_prototype_schema(migrated_engine)
    with Session(migrated_engine) as session:
        yield session


def seed_recipe(db: Session, restaurant_name: str) -> tuple[uuid.UUID, uuid.UUID]:
    """Creates a restaurant, menu item, and recipe; returns (restaurant_id, recipe_id)."""
    restaurant_id: uuid.UUID = db.execute(
        text("INSERT INTO restaurants (name) VALUES (:name) RETURNING id"),
        {"name": restaurant_name},
    ).scalar_one()
    menu_item_id: uuid.UUID = db.execute(
        text("""
            INSERT INTO menu_items (restaurant_id, provider, pos_item_id, name, price, currency)
            VALUES (:restaurant_id, 'TOAST', :pos_item_id, 'Souvlaki plate', 18.50, 'USD')
            RETURNING id
        """),
        {"restaurant_id": restaurant_id, "pos_item_id": f"item-{uuid.uuid4().hex[:8]}"},
    ).scalar_one()
    recipe_id: uuid.UUID = db.execute(
        text("""
            INSERT INTO recipes (restaurant_id, menu_item_id)
            VALUES (:restaurant_id, :menu_item_id)
            RETURNING id
        """),
        {"restaurant_id": restaurant_id, "menu_item_id": menu_item_id},
    ).scalar_one()
    return restaurant_id, recipe_id


def open_version(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    recipe_id: uuid.UUID,
    effective_from: datetime,
    chicken_grams: Decimal,
) -> uuid.UUID:
    """Closes any currently open version at ``effective_from`` and inserts the new open interval."""
    db.execute(
        text("""
            UPDATE spike_recipe_versions
            SET effective_period = tstzrange(lower(effective_period), :effective_from, '[)')
            WHERE restaurant_id = :restaurant_id
              AND recipe_id = :recipe_id
              AND upper_inf(effective_period)
              AND lower(effective_period) < :effective_from
        """),
        {
            "restaurant_id": restaurant_id,
            "recipe_id": recipe_id,
            "effective_from": effective_from,
        },
    )
    version_id: uuid.UUID = db.execute(
        text("""
            INSERT INTO spike_recipe_versions (
                restaurant_id, recipe_id, effective_period, chicken_grams
            )
            VALUES (
                :restaurant_id, :recipe_id, tstzrange(:effective_from, NULL, '[)'), :chicken_grams
            )
            RETURNING id
        """),
        {
            "restaurant_id": restaurant_id,
            "recipe_id": recipe_id,
            "effective_from": effective_from,
            "chicken_grams": chicken_grams,
        },
    ).scalar_one()
    return version_id


def lookup_grams_at(
    db: Session, *, restaurant_id: uuid.UUID, recipe_id: uuid.UUID, at: datetime
) -> Decimal | None:
    row = db.execute(
        text("""
            SELECT chicken_grams
            FROM spike_recipe_versions
            WHERE restaurant_id = :restaurant_id
              AND recipe_id = :recipe_id
              AND effective_period @> CAST(:at AS timestamptz)
        """),
        {"restaurant_id": restaurant_id, "recipe_id": recipe_id, "at": at},
    ).first()
    return None if row is None else Decimal(row.chicken_grams)


def test_prototype_migration_is_idempotent(migrated_engine: Engine) -> None:
    apply_prototype_schema(migrated_engine)
    apply_prototype_schema(migrated_engine)
    with migrated_engine.connect() as connection:
        constraint_type = connection.execute(
            text("""
                SELECT contype
                FROM pg_constraint
                WHERE conname = 'ex_spike_recipe_versions_no_overlap'
            """)
        ).scalar_one()
    assert constraint_type == "x"


def test_closing_and_opening_versions_preserves_point_in_time_history(spike_db: Session) -> None:
    restaurant_id, recipe_id = seed_recipe(spike_db, "Mykonos Grill")
    t0 = datetime(2026, 9, 1, 10, 0, tzinfo=UTC)
    t1 = t0 + timedelta(days=7)

    open_version(
        spike_db,
        restaurant_id=restaurant_id,
        recipe_id=recipe_id,
        effective_from=t0,
        chicken_grams=Decimal("200.0000"),
    )
    open_version(
        spike_db,
        restaurant_id=restaurant_id,
        recipe_id=recipe_id,
        effective_from=t1,
        chicken_grams=Decimal("220.0000"),
    )
    spike_db.commit()

    assert (
        lookup_grams_at(
            spike_db, restaurant_id=restaurant_id, recipe_id=recipe_id, at=t0 - timedelta(seconds=1)
        )
        is None
    )
    assert lookup_grams_at(
        spike_db, restaurant_id=restaurant_id, recipe_id=recipe_id, at=t0
    ) == Decimal("200.0000")
    assert lookup_grams_at(
        spike_db, restaurant_id=restaurant_id, recipe_id=recipe_id, at=t1 - timedelta(seconds=1)
    ) == Decimal("200.0000")
    # Half-open [t0, t1) + [t1, infinity) resolves exact boundary t1 cleanly to version 2.
    assert lookup_grams_at(
        spike_db, restaurant_id=restaurant_id, recipe_id=recipe_id, at=t1
    ) == Decimal("220.0000")
    assert lookup_grams_at(
        spike_db, restaurant_id=restaurant_id, recipe_id=recipe_id, at=t1 + timedelta(days=30)
    ) == Decimal("220.0000")


def test_exclusion_constraint_blocks_overlapping_intervals(spike_db: Session) -> None:
    restaurant_id, recipe_id = seed_recipe(spike_db, "Mykonos Grill")
    t0 = datetime(2026, 9, 1, 10, 0, tzinfo=UTC)
    t1 = t0 + timedelta(days=7)

    open_version(
        spike_db,
        restaurant_id=restaurant_id,
        recipe_id=recipe_id,
        effective_from=t0,
        chicken_grams=Decimal("200.0000"),
    )
    open_version(
        spike_db,
        restaurant_id=restaurant_id,
        recipe_id=recipe_id,
        effective_from=t1,
        chicken_grams=Decimal("220.0000"),
    )
    spike_db.commit()

    # Forgetting to close the active [t1, infinity) interval triggers ExclusionViolation.
    with pytest.raises(IntegrityError) as exc_info:
        spike_db.execute(
            text("""
                INSERT INTO spike_recipe_versions (
                    restaurant_id, recipe_id, effective_period, chicken_grams
                )
                VALUES (
                    :restaurant_id, :recipe_id, tstzrange(:overlap_start, NULL, '[)'), 240.0000
                )
            """),
            {
                "restaurant_id": restaurant_id,
                "recipe_id": recipe_id,
                "overlap_start": t1 + timedelta(days=1),
            },
        )
    assert isinstance(exc_info.value.orig, psycopg.errors.ExclusionViolation)
    spike_db.rollback()

    # Back-dating into the closed [t0, t1) range is also blocked by the GiST exclusion index.
    with pytest.raises(IntegrityError) as backdate_exc:
        spike_db.execute(
            text("""
                INSERT INTO spike_recipe_versions (
                    restaurant_id, recipe_id, effective_period, chicken_grams
                )
                VALUES (
                    :restaurant_id,
                    :recipe_id,
                    tstzrange(:back_start, :back_end, '[)'),
                    180.0000
                )
            """),
            {
                "restaurant_id": restaurant_id,
                "recipe_id": recipe_id,
                "back_start": t0 + timedelta(days=1),
                "back_end": t1 + timedelta(days=1),
            },
        )
    assert isinstance(backdate_exc.value.orig, psycopg.errors.ExclusionViolation)


def test_different_restaurants_can_hold_identical_effective_periods(spike_db: Session) -> None:
    rest_a, recipe_a = seed_recipe(spike_db, "Mykonos Grill")
    rest_b, recipe_b = seed_recipe(spike_db, "Athens Bistro")
    t0 = datetime(2026, 9, 1, 10, 0, tzinfo=UTC)

    open_version(
        spike_db,
        restaurant_id=rest_a,
        recipe_id=recipe_a,
        effective_from=t0,
        chicken_grams=Decimal("200.0000"),
    )
    open_version(
        spike_db,
        restaurant_id=rest_b,
        recipe_id=recipe_b,
        effective_from=t0,
        chicken_grams=Decimal("150.0000"),
    )
    spike_db.commit()

    assert lookup_grams_at(spike_db, restaurant_id=rest_a, recipe_id=recipe_a, at=t0) == Decimal(
        "200.0000"
    )
    assert lookup_grams_at(spike_db, restaurant_id=rest_b, recipe_id=recipe_b, at=t0) == Decimal(
        "150.0000"
    )
    assert lookup_grams_at(spike_db, restaurant_id=rest_b, recipe_id=recipe_a, at=t0) is None
