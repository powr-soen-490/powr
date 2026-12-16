#!/usr/bin/env python
# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Times a full ingredient usage recalculation on a restaurant's imported sales (issue #184).

Target: two years of Mykonos Grill's sales recompute in under 60 s.

Needs the database running (DATABASE_URL in the repository's .env) and sales imported from
Toast. From backend/:

    python scripts/benchmark_usage.py --restaurant <id>
    python scripts/benchmark_usage.py --restaurant <id> --days 365 --runs 3

Everything happens in one transaction that is always rolled back, so nothing is kept. Dishes
without a recipe get a made-up one for the run (three ingredients a plate, and one "add" line
for each modifier sold with the dish), so every sale is counted; dishes that have a recipe keep
it. Only totals are printed; nothing leaves this machine.
"""

import argparse
import sys
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import UUID

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import create_session_factory  # noqa: E402
from app.modules.usage.service import recompute_usage  # noqa: E402

TARGET_SECONDS = 60
MADE_UP_INGREDIENTS = (("Benchmark protein", "200"), ("Benchmark vegetables", "120"))
MADE_UP_COUNT = ("Benchmark bread", "1")
LONG_AGO = datetime(2000, 1, 1, tzinfo=UTC)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--restaurant", type=UUID, required=True, help="the restaurant's id")
    parser.add_argument("--days", type=int, default=730, help="days of sales to recompute")
    parser.add_argument("--runs", type=int, default=1, help="times to repeat the timing")
    args = parser.parse_args()

    session_factory = create_session_factory(str(get_settings().database_url))
    with session_factory() as db:
        try:
            benchmark(db, args.restaurant, args.days, args.runs)
        finally:
            db.rollback()  # nothing from the benchmark is kept
    print("Rolled back: the database is as it was.")


def benchmark(db: Session, restaurant_id: UUID, days: int, runs: int) -> None:
    first_day, last_day = sales_span(db, restaurant_id)
    start = max(first_day, last_day - timedelta(days=days - 1))
    covered = (last_day - start).days + 1
    lines = count_lines(db, restaurant_id, start, last_day)
    print(f"Sales from {start} to {last_day}: {covered} days, {lines} sale lines.")
    if covered < days:
        print(f"Note: only {covered} of the {days} days asked for have sales.")
    mapped = add_made_up_recipes(db, restaurant_id, start, last_day)
    print(f"Made-up recipes for {mapped} dishes (rolled back at the end).")

    timings = []
    for attempt in range(1, runs + 1):
        began = time.perf_counter()
        result = recompute_usage(db, restaurant_id=restaurant_id, start=start, end=last_day)
        elapsed = time.perf_counter() - began
        timings.append(elapsed)
        print(f"Run {attempt}: {elapsed:.2f} s, {result.rows} usage rows saved.")
    best = min(timings)
    verdict = "meets" if best < TARGET_SECONDS else "misses"
    print(
        f"Best of {runs}: {best:.2f} s for {covered} days ({verdict} the {TARGET_SECONDS} s goal)."
    )


def sales_span(db: Session, restaurant_id: UUID) -> tuple[date, date]:
    span = db.execute(
        text("""
            SELECT min(business_date), max(business_date) FROM sales_orders
            WHERE restaurant_id = :restaurant_id AND NOT is_mock
        """),
        {"restaurant_id": restaurant_id},
    ).one()
    if span[0] is None:
        raise SystemExit("This restaurant has no imported sales.")
    return span[0], span[1]


def count_lines(db: Session, restaurant_id: UUID, start: date, end: date) -> int:
    count: int = db.execute(
        text("""
            SELECT count(*) FROM sales_order_lines
            WHERE restaurant_id = :restaurant_id AND business_date BETWEEN :start AND :end
        """),
        {"restaurant_id": restaurant_id, "start": start, "end": end},
    ).scalar_one()
    return count


def add_made_up_recipes(db: Session, restaurant_id: UUID, start: date, end: date) -> int:
    """Give every dish sold from start to end without a recipe a made-up one."""
    keys = {"restaurant_id": restaurant_id, "start": start, "end": end, "long_ago": LONG_AGO}
    ingredient_ids = [
        add_ingredient(db, restaurant_id, name, "mass", "g") for name, _ in MADE_UP_INGREDIENTS
    ]
    bread_id = add_ingredient(db, restaurant_id, MADE_UP_COUNT[0], "count", "each")
    versions = (
        db.execute(
            text("""
            WITH sold AS (
                SELECT DISTINCT mi.id
                FROM sales_order_lines AS line
                JOIN sales_orders AS o
                  ON o.id = line.sales_order_id AND o.restaurant_id = line.restaurant_id
                JOIN menu_items AS mi
                  ON mi.restaurant_id = line.restaurant_id AND mi.provider = o.provider
                 AND mi.pos_item_id = line.pos_item_id
                WHERE line.restaurant_id = :restaurant_id
                  AND line.business_date BETWEEN :start AND :end
                  AND NOT EXISTS (
                      SELECT 1 FROM recipes AS r
                      WHERE r.restaurant_id = :restaurant_id AND r.menu_item_id = mi.id
                  )
            ),
            new_recipes AS (
                INSERT INTO recipes (restaurant_id, menu_item_id)
                SELECT :restaurant_id, id FROM sold
                RETURNING id
            )
            INSERT INTO recipe_versions (restaurant_id, recipe_id, effective_from, menu_item_name)
            SELECT :restaurant_id, id, :long_ago, 'Benchmark' FROM new_recipes
            RETURNING id
        """),
            keys,
        )
        .scalars()
        .all()
    )
    lines = [
        *zip(ingredient_ids, (quantity for _, quantity in MADE_UP_INGREDIENTS), strict=True),
        (bread_id, MADE_UP_COUNT[1]),
    ]
    for ingredient_id, quantity in lines:
        db.execute(
            text("""
                INSERT INTO recipe_lines (restaurant_id, recipe_version_id, ingredient_id,
                                          quantity, entered_quantity, entered_unit)
                SELECT :restaurant_id, id, :ingredient_id, :quantity, :quantity, 'g'
                FROM unnest(CAST(:versions AS uuid[])) AS id
            """),
            {**keys, "ingredient_id": ingredient_id, "quantity": quantity, "versions": versions},
        )
    db.execute(
        text("""
            INSERT INTO recipe_modifier_lines (restaurant_id, recipe_version_id, menu_modifier_id,
                                               ingredient_id, effect, quantity, entered_quantity,
                                               entered_unit)
            SELECT DISTINCT :restaurant_id, v.id, mm.id, CAST(:ingredient_id AS uuid), 'add',
                   10, 10, 'g'
            FROM recipe_versions AS v
            JOIN recipes AS r ON r.id = v.recipe_id
            JOIN menu_items AS mi ON mi.id = r.menu_item_id
            JOIN sales_order_lines AS line
              ON line.restaurant_id = mi.restaurant_id AND line.pos_item_id = mi.pos_item_id
             AND line.business_date BETWEEN :start AND :end
            CROSS JOIN LATERAL jsonb_array_elements(line.modifiers) AS chosen
            JOIN menu_modifiers AS mm
              ON mm.restaurant_id = mi.restaurant_id AND mm.provider = mi.provider
             AND mm.pos_modifier_id = chosen ->> 'pos_item_id'
            WHERE v.id = ANY(CAST(:versions AS uuid[]))
        """),
        {**keys, "ingredient_id": ingredient_ids[0], "versions": versions},
    )
    return len(versions)


def add_ingredient(db: Session, restaurant_id: UUID, name: str, kind: str, unit: str) -> UUID:
    ingredient_id: UUID = db.execute(
        text("""
            INSERT INTO ingredients (restaurant_id, name, kind, base_unit)
            VALUES (:restaurant_id, :name, :kind, :unit) RETURNING id
        """),
        {"restaurant_id": restaurant_id, "name": name, "kind": kind, "unit": unit},
    ).scalar_one()
    return ingredient_id


if __name__ == "__main__":
    main()
