# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Benchmark point-in-time recipe lookups over 90 days of synthetic POS sales (#172).

From backend/:
    DATABASE_URL=postgresql://powr_user:powr_password@localhost:5432/powr_dev \
        python -m scripts.benchmark_recipe_lookup

Creates a temporary throwaway database next to DATABASE_URL, applies the repo schema plus
the isolated tstzrange prototype table, seeds 90 days of POS sales across two tenants, and
runs EXPLAIN (ANALYZE, BUFFERS) for three point-in-time lookup strategies before dropping the
temporary database.
"""

import argparse
import sys
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import Engine, create_engine, make_url, text

from app.core.config import get_settings
from app.core.database import migrate_up

RANGE_TABLE_DDL = """
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE IF NOT EXISTS spike_recipe_versions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    restaurant_id UUID NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    recipe_id UUID NOT NULL,
    effective_period TSTZRANGE NOT NULL,
    quantity NUMERIC(12, 4) NOT NULL CHECK (quantity > 0),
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

LATERAL_ROLLUP_SQL = """
SELECT mi.pos_item_id,
       sum(sol.quantity * rl.quantity) AS total_used
FROM sales_orders AS o
JOIN sales_order_lines AS sol
  ON sol.sales_order_id = o.id
 AND sol.restaurant_id = o.restaurant_id
JOIN menu_items AS mi
  ON mi.restaurant_id = o.restaurant_id
 AND mi.provider = o.provider
 AND mi.pos_item_id = sol.pos_item_id
JOIN recipes AS r
  ON r.restaurant_id = o.restaurant_id
 AND r.menu_item_id = mi.id
JOIN LATERAL (
    SELECT v.id
    FROM recipe_versions AS v
    WHERE v.restaurant_id = o.restaurant_id
      AND v.recipe_id = r.id
      AND v.effective_from <= o.opened_at
    ORDER BY v.effective_from DESC
    LIMIT 1
) AS rv ON true
JOIN recipe_lines AS rl
  ON rl.restaurant_id = o.restaurant_id
 AND rl.recipe_version_id = rv.id
WHERE o.restaurant_id = :restaurant_id
  AND o.opened_at >= :window_start
  AND o.opened_at < :window_end
  AND NOT o.is_mock
  AND NOT sol.is_voided
GROUP BY mi.pos_item_id
ORDER BY mi.pos_item_id
"""

RANGE_ROLLUP_SQL = """
SELECT mi.pos_item_id,
       sum(sol.quantity * sv.quantity) AS total_used
FROM sales_orders AS o
JOIN sales_order_lines AS sol
  ON sol.sales_order_id = o.id
 AND sol.restaurant_id = o.restaurant_id
JOIN menu_items AS mi
  ON mi.restaurant_id = o.restaurant_id
 AND mi.provider = o.provider
 AND mi.pos_item_id = sol.pos_item_id
JOIN recipes AS r
  ON r.restaurant_id = o.restaurant_id
 AND r.menu_item_id = mi.id
JOIN spike_recipe_versions AS sv
  ON sv.restaurant_id = o.restaurant_id
 AND sv.recipe_id = r.id
 AND sv.effective_period @> o.opened_at
WHERE o.restaurant_id = :restaurant_id
  AND o.opened_at >= :window_start
  AND o.opened_at < :window_end
  AND NOT o.is_mock
  AND NOT sol.is_voided
GROUP BY mi.pos_item_id
ORDER BY mi.pos_item_id
"""

ADD_LOOKUP_INDEXES_SQL = """
CREATE INDEX IF NOT EXISTS idx_recipe_versions_lookup
    ON recipe_versions (restaurant_id, recipe_id, effective_from DESC);
CREATE INDEX IF NOT EXISTS idx_sales_orders_opened
    ON sales_orders (restaurant_id, opened_at);
"""


@dataclass(frozen=True)
class BenchmarkConfig:
    days: int
    orders_per_day: int
    lines_per_order: int
    items: int
    versions_per_item: int
    keep_db: bool


def create_temp_database(base_url: str) -> tuple[Engine, str]:
    """Creates an isolated throwaway database and applies repo + spike schemas."""
    db_name = f"powr_bench_{uuid.uuid4().hex[:10]}"
    url = make_url(base_url)
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{db_name}"'))
    finally:
        admin.dispose()

    bench_url = url.set(database=db_name)
    engine = create_engine(bench_url)
    try:
        migrate_up(engine)
        raw = engine.raw_connection()
        try:
            raw.cursor().execute(RANGE_TABLE_DDL)
            raw.commit()
        finally:
            raw.close()
    except BaseException:
        engine.dispose()
        drop_temp_database(base_url, db_name)
        raise
    return engine, db_name


def drop_temp_database(base_url: str, db_name: str) -> None:
    admin = create_engine(make_url(base_url), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)'))
    finally:
        admin.dispose()


def seed_restaurant(
    engine: Engine, *, name: str, start_at: datetime, config: BenchmarkConfig
) -> uuid.UUID:
    """Seeds menu items, multi-version recipes, and 90-day POS orders for one restaurant."""
    with engine.begin() as conn:
        rest_id: uuid.UUID = conn.execute(
            text("INSERT INTO restaurants (name) VALUES (:name) RETURNING id"),
            {"name": name},
        ).scalar_one()
        ing_id: uuid.UUID = conn.execute(
            text("""
                INSERT INTO ingredients (restaurant_id, name, kind, base_unit)
                VALUES (:restaurant_id, 'Chicken breast', 'mass', 'g')
                RETURNING id
            """),
            {"restaurant_id": rest_id},
        ).scalar_one()
        _seed_recipes_and_versions(conn, rest_id, ing_id, start_at, config)
        _seed_sales(conn, rest_id, start_at, config)
    return rest_id


def _seed_recipes_and_versions(
    conn: object,
    rest_id: uuid.UUID,
    ing_id: uuid.UUID,
    start_at: datetime,
    config: BenchmarkConfig,
) -> None:
    # SQLAlchemy Connection has .execute(); keep helper concise and typed cleanly.
    from sqlalchemy import Connection

    assert isinstance(conn, Connection)
    step_days = max(1, config.days // config.versions_per_item)
    for item_idx in range(config.items):
        pos_item_id = f"item-{item_idx:03d}"
        menu_item_id: uuid.UUID = conn.execute(
            text("""
                INSERT INTO menu_items (
                    restaurant_id, provider, pos_item_id, name, price, currency
                )
                VALUES (:restaurant_id, 'TOAST', :pos_item_id, :name, 16.00, 'USD')
                RETURNING id
            """),
            {
                "restaurant_id": rest_id,
                "pos_item_id": pos_item_id,
                "name": f"Dish {item_idx:03d}",
            },
        ).scalar_one()
        recipe_id: uuid.UUID = conn.execute(
            text("""
                INSERT INTO recipes (restaurant_id, menu_item_id)
                VALUES (:restaurant_id, :menu_item_id)
                RETURNING id
            """),
            {"restaurant_id": rest_id, "menu_item_id": menu_item_id},
        ).scalar_one()
        for ver_idx in range(config.versions_per_item):
            eff_from = start_at + timedelta(days=ver_idx * step_days)
            eff_to = (
                None
                if ver_idx == config.versions_per_item - 1
                else start_at + timedelta(days=(ver_idx + 1) * step_days)
            )
            qty = Decimal(150 + ver_idx * 15)
            ver_id: uuid.UUID = conn.execute(
                text("""
                    INSERT INTO recipe_versions (
                        restaurant_id, recipe_id, effective_from, menu_item_name, menu_item_price
                    )
                    VALUES (:restaurant_id, :recipe_id, :effective_from, :name, 16.00)
                    RETURNING id
                """),
                {
                    "restaurant_id": rest_id,
                    "recipe_id": recipe_id,
                    "effective_from": eff_from,
                    "name": f"Dish {item_idx:03d}",
                },
            ).scalar_one()
            conn.execute(
                text("""
                    INSERT INTO recipe_lines (
                        restaurant_id, recipe_version_id, ingredient_id,
                        quantity, entered_quantity, entered_unit
                    )
                    VALUES (:restaurant_id, :version_id, :ing_id, :qty, :qty, 'g')
                """),
                {"restaurant_id": rest_id, "version_id": ver_id, "ing_id": ing_id, "qty": qty},
            )
            conn.execute(
                text("""
                    INSERT INTO spike_recipe_versions (
                        restaurant_id, recipe_id, effective_period, quantity
                    )
                    VALUES (
                        :restaurant_id,
                        :recipe_id,
                        tstzrange(:eff_from, :eff_to, '[)'),
                        :qty
                    )
                """),
                {
                    "restaurant_id": rest_id,
                    "recipe_id": recipe_id,
                    "eff_from": eff_from,
                    "eff_to": eff_to,
                    "qty": qty,
                },
            )


def _seed_sales(
    conn: object, rest_id: uuid.UUID, start_at: datetime, config: BenchmarkConfig
) -> None:
    from sqlalchemy import Connection

    assert isinstance(conn, Connection)
    total_orders = config.days * config.orders_per_day
    conn.execute(
        text("""
            WITH generated_orders AS (
                INSERT INTO sales_orders (
                    restaurant_id, provider, pos_order_id, business_date, opened_at, is_mock
                )
                SELECT
                    :restaurant_id,
                    'TOAST',
                    'ord-' || g::text,
                    (:start_at + ((g / :orders_per_day) || ' days')::interval)::date,
                    :start_at
                        + ((g / :orders_per_day) || ' days')::interval
                        + (((g % :orders_per_day) * 3) || ' minutes')::interval,
                    false
                FROM generate_series(0, :total_orders - 1) AS g
                RETURNING id, pos_order_id, business_date
            )
            INSERT INTO sales_order_lines (
                restaurant_id, sales_order_id, pos_line_id, pos_item_id,
                item_name, quantity, price, business_date, is_voided
            )
            SELECT
                :restaurant_id,
                o.id,
                'line-' || line_num::text,
                'item-' || lpad((((substr(o.pos_order_id, 5)::int + line_num) % :items))::text,
                                3, '0'),
                'Dish',
                1.0000,
                16.00,
                o.business_date,
                false
            FROM generated_orders AS o
            CROSS JOIN generate_series(1, :lines_per_order) AS line_num
        """),
        {
            "restaurant_id": rest_id,
            "start_at": start_at,
            "orders_per_day": config.orders_per_day,
            "total_orders": total_orders,
            "lines_per_order": config.lines_per_order,
            "items": config.items,
        },
    )


def vacuum_analyze(engine: Engine) -> None:
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("VACUUM ANALYZE"))


def run_explain(
    engine: Engine, label: str, sql: str, params: dict[str, object]
) -> tuple[list[str], dict[str, Decimal]]:
    with engine.connect() as conn:
        plan_rows = conn.execute(text(f"EXPLAIN (ANALYZE, BUFFERS) {sql}"), params).scalars().all()
        totals = conn.execute(text(sql), params).all()
    per_item = {str(row.pos_item_id): Decimal(row.total_used) for row in totals}
    grand_total = sum(per_item.values(), Decimal(0))
    print(f"\n=== {label} (items={len(per_item)}, grand_total={grand_total}) ===")
    for line in plan_rows:
        print(line)
    return list(plan_rows), per_item


def _assert_matching_results(
    baseline: dict[str, Decimal],
    indexed: dict[str, Decimal],
    ranged: dict[str, Decimal],
) -> None:
    for name, candidate in (("indexed", indexed), ("tstzrange", ranged)):
        if candidate != baseline:
            raise AssertionError(
                f"Per-item mismatch between baseline and {name}: "
                f"baseline={baseline!r}, {name}={candidate!r}"
            )


def parse_args() -> BenchmarkConfig:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--orders-per-day", type=int, default=250)
    parser.add_argument("--lines-per-order", type=int, default=3)
    parser.add_argument("--items", type=int, default=40)
    parser.add_argument("--versions-per-item", type=int, default=5)
    parser.add_argument("--keep-db", action="store_true")
    args = parser.parse_args()
    return BenchmarkConfig(
        days=args.days,
        orders_per_day=args.orders_per_day,
        lines_per_order=args.lines_per_order,
        items=args.items,
        versions_per_item=args.versions_per_item,
        keep_db=args.keep_db,
    )


def main() -> None:
    settings = get_settings()
    if settings.environment == "production":
        sys.exit("Refusing to run benchmark against ENVIRONMENT=production.")
    config = parse_args()
    base_url = str(settings.database_url)
    engine, db_name = create_temp_database(base_url)
    start_at = datetime(2026, 9, 1, 8, 0, tzinfo=UTC)
    end_at = start_at + timedelta(days=config.days)
    try:
        target_id = seed_restaurant(engine, name="Target Bistro", start_at=start_at, config=config)
        seed_restaurant(engine, name="Other Tenant", start_at=start_at, config=config)
        vacuum_analyze(engine)
        params: dict[str, object] = {
            "restaurant_id": target_id,
            "window_start": start_at,
            "window_end": end_at,
        }
        orders = config.days * config.orders_per_day
        lines = orders * config.lines_per_order
        print(
            f"Seeded 2 tenants x ({orders} orders, {lines} lines, {config.items} items, "
            f"{config.versions_per_item} versions/item) in {db_name}"
        )

        _, per_item_a = run_explain(
            engine,
            "A. Baseline 07_recipes.sql (LATERAL effective_from <= opened_at)",
            LATERAL_ROLLUP_SQL,
            params,
        )

        with engine.begin() as conn:
            conn.execute(text(ADD_LOOKUP_INDEXES_SQL))
        vacuum_analyze(engine)

        _, per_item_b = run_explain(
            engine,
            "B. Indexed (restaurant_id, recipe_id, effective_from DESC) + opened_at",
            LATERAL_ROLLUP_SQL,
            params,
        )
        _, per_item_c = run_explain(
            engine,
            "C. tstzrange + GiST exclusion index (effective_period @> opened_at)",
            RANGE_ROLLUP_SQL,
            params,
        )
        _assert_matching_results(per_item_a, per_item_b, per_item_c)
        grand_total = sum(per_item_a.values(), Decimal(0))
        print(
            f"\nVerified all 3 strategies produced identical per-item usage across "
            f"{len(per_item_a)} items (total_used={grand_total})"
        )
    finally:
        engine.dispose()
        if not config.keep_db:
            drop_temp_database(base_url, db_name)


if __name__ == "__main__":
    main()
