# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Database writes of the ingredient forecast. Nothing here commits.

A forecast run's dish forecast (P10, P50 and P90 plates per dish per day) is turned into
ingredient quantities with the same recipes as the usage:

- Each forecast day uses the dish's recipe version in effect that day (one that starts during
  the day counts from that day), and the first version also covers days before it. The day ends
  at midnight in the restaurant's time zone (UTC when it has none): a recipe changed at 9 p.m. in
  Miami counts for that day, not the next.
- Modifiers are not forecast, so each dish gets its average per plate over the 28 days of
  sales before the forecast starts: 40 extra feta on 200 salads adds 0.2 x 30 g = 6 g a plate.
  A plate never uses less than none of an ingredient.
- An ingredient's P10, P50 and P90 are the sums of its dishes' P10, P50 and P90. That assumes
  every dish has its slow (or busy) day together, so the band is wider than it really is.

Dishes without a recipe add nothing.
"""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

MODIFIER_DAYS = 28


def delete_forecast(db: Session, *, restaurant_id: UUID, run_id: UUID) -> None:
    db.execute(
        text(
            "DELETE FROM ingredient_forecasts "
            "WHERE restaurant_id = :restaurant_id AND forecast_run_id = :run_id"
        ),
        {"restaurant_id": restaurant_id, "run_id": run_id},
    )


def insert_forecast(db: Session, *, restaurant_id: UUID, run_id: UUID) -> int:
    """Work out and save the run's ingredient forecast. Returns the number of rows saved.
    Delete the run's rows first."""
    result = db.execute(
        _INSERT_FORECAST,
        {"restaurant_id": restaurant_id, "run_id": run_id, "modifier_days": MODIFIER_DAYS},
    )
    return int(result.rowcount)  # type: ignore[attr-defined]


_INSERT_FORECAST = text("""
    WITH run AS (
        SELECT id, provider, training_end FROM forecast_runs
        WHERE id = :run_id AND restaurant_id = :restaurant_id
    ),
    place AS (
        SELECT coalesce(
            (SELECT zone.name FROM pg_timezone_names AS zone WHERE zone.name = r.time_zone),
            'UTC'
        ) AS time_zone
        FROM restaurants AS r WHERE r.id = :restaurant_id
    ),
    dishes AS (
        SELECT f.business_date, mi.id AS menu_item_id, f.p10, f.p50, f.p90
        FROM dish_forecasts AS f
        JOIN run ON run.id = f.forecast_run_id
        JOIN menu_items AS mi
          ON mi.restaurant_id = f.restaurant_id AND mi.provider = run.provider
         AND mi.pos_item_id = f.pos_item_id
        WHERE f.restaurant_id = :restaurant_id
    ),
    dish_versions AS (
        SELECT d.*, coalesce(
            (SELECT v.id FROM recipes AS r
             JOIN recipe_versions AS v
               ON v.recipe_id = r.id AND v.restaurant_id = r.restaurant_id
             WHERE r.restaurant_id = :restaurant_id AND r.menu_item_id = d.menu_item_id
               AND v.effective_from < (d.business_date + 1)::timestamp AT TIME ZONE place.time_zone
             ORDER BY v.effective_from DESC LIMIT 1),
            (SELECT v.id FROM recipes AS r
             JOIN recipe_versions AS v
               ON v.recipe_id = r.id AND v.restaurant_id = r.restaurant_id
             WHERE r.restaurant_id = :restaurant_id AND r.menu_item_id = d.menu_item_id
             ORDER BY v.effective_from LIMIT 1)
        ) AS version_id
        FROM dishes AS d CROSS JOIN place
    ),
    recent AS (
        SELECT mi.id AS menu_item_id, line.quantity, line.modifiers, o.provider
        FROM sales_order_lines AS line
        JOIN sales_orders AS o
          ON o.id = line.sales_order_id AND o.restaurant_id = line.restaurant_id
        JOIN run ON run.provider = o.provider
        JOIN menu_items AS mi
          ON mi.restaurant_id = line.restaurant_id AND mi.provider = o.provider
         AND mi.pos_item_id = line.pos_item_id
        WHERE line.restaurant_id = :restaurant_id
          AND line.business_date BETWEEN run.training_end - (:modifier_days - 1)
                                     AND run.training_end
          AND NOT line.is_voided AND NOT o.is_mock
    ),
    plates AS (
        SELECT menu_item_id, sum(quantity) AS plates FROM recent GROUP BY menu_item_id
    ),
    modifier_rates AS (
        SELECT recent.menu_item_id, mm.id AS modifier_id,
               sum(CAST(chosen ->> 'quantity' AS numeric)) / plates.plates AS per_plate
        FROM recent
        CROSS JOIN LATERAL jsonb_array_elements(recent.modifiers) AS chosen
        JOIN menu_modifiers AS mm
          ON mm.restaurant_id = :restaurant_id AND mm.provider = recent.provider
         AND mm.pos_modifier_id = chosen ->> 'pos_item_id'
        JOIN plates ON plates.menu_item_id = recent.menu_item_id
        GROUP BY recent.menu_item_id, mm.id, plates.plates
    ),
    per_plate AS (
        SELECT dv.business_date, dv.menu_item_id, dv.p10, dv.p50, dv.p90, amount.ingredient_id,
               greatest(sum(amount.quantity), 0) AS quantity
        FROM dish_versions AS dv
        CROSS JOIN LATERAL (
            SELECT recipe.ingredient_id, recipe.quantity
            FROM recipe_lines AS recipe WHERE recipe.recipe_version_id = dv.version_id
            UNION ALL
            SELECT change.ingredient_id,
                   CASE change.effect WHEN 'add' THEN 1 ELSE -1 END
                   * rate.per_plate * change.quantity
            FROM recipe_modifier_lines AS change
            JOIN modifier_rates AS rate
              ON rate.menu_item_id = dv.menu_item_id AND rate.modifier_id = change.menu_modifier_id
            WHERE change.recipe_version_id = dv.version_id
        ) AS amount
        GROUP BY dv.business_date, dv.menu_item_id, dv.p10, dv.p50, dv.p90, amount.ingredient_id
    )
    INSERT INTO ingredient_forecasts
        (restaurant_id, forecast_run_id, ingredient_id, business_date, p10, p50, p90)
    SELECT :restaurant_id, :run_id, ingredient_id, business_date,
           round(sum(p10 * quantity), 4), round(sum(p50 * quantity), 4),
           round(sum(p90 * quantity), 4)
    FROM per_plate
    GROUP BY ingredient_id, business_date
    HAVING sum(p90 * quantity) > 0
""")
