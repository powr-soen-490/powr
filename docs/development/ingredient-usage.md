# Ingredient usage

How powr turns dish sales and dish forecasts into ingredient quantities (issue #184, user story
#80): the rules, when the numbers are recalculated, what the Forecast page shows, and how to time
it. Back to the [README](../../README.md).

The code is in `backend/app/modules/usage/`. The tables are in `backend/db/23_ingredient_usage.sql`.

## What gets saved

| Table | One row per | Filled by |
|---|---|---|
| `ingredient_usage` | day × dish × ingredient: what that dish used of that ingredient that day | `service.recompute_usage` |
| `ingredient_forecasts` | forecast run × ingredient × day: P10, P50 and P90 | `forecast_service.build_ingredient_forecast` |

Quantities are `NUMERIC` in the ingredient's base unit (g, ml or each); the Forecast page shows kg,
L and each. Keeping the dish in `ingredient_usage` lets a recipe change recompute one dish, and lets
the page say which dishes used an ingredient most.

## The rules, with an example

A Horiatiki salad's recipe says 40 g feta and 80 g tomato. An "Extra feta" modifier adds 30 g feta;
"No tomato" removes 80 g tomato.

- **Recipe lines:** grams per plate × plates sold. 10 salads → 400 g feta, 800 g tomato.
- **Which recipe version:** the one in effect when the order was opened (`opened_at`). The grams are
  added to the line's `business_date`, so a sale after midnight still counts for that business day.
- **A dish's first version covers all earlier sales.** Mapping a dish today gives it its whole sales
  history. This holds for a first version scheduled in the future too.
- **"Add" modifiers:** modifier quantity × the modifier's line. Toast's modifier quantity is already
  the total for the line (checked in real data), so it is not multiplied by the plates again.
- **"Remove" modifiers** subtract, but one sale line never goes below zero for an ingredient. A
  modifier with no recipe lines adds nothing.
- **Left out:** voided lines, mock orders, and dishes with no recipe (see "Coverage").

The whole calculation is one SQL statement (`repository.py`) so it runs in the database, not in
Python. `tests/integration/test_ingredient_usage_week.py` checks it against a plain Python version
of the same rules on the recorded Toast week.

## When it is recalculated

| Event | What is recalculated | Where |
|---|---|---|
| A sales import saves a day | that day, in the same transaction | `pos/import_service.py` |
| A recipe version is saved | that dish: its whole history if it is the first version, otherwise from the new version's start date minus 2 days of margin; and the latest run's ingredient forecast. All in the same transaction | `recipes/recipe_service.py` |
| A forecast run finishes | the run's ingredient forecast, before the run is marked done | `forecasting/service.py` |
| An owner asks | everything, and the latest run's ingredient forecast: `POST /api/usage/recompute` | `usage/router.py` |

Recalculating deletes the rows in the range and inserts them again, so running it twice gives the
same result.

## Ingredient forecast

For each forecast day, every dish's P10, P50 and P90 is multiplied by the grams per plate of the
recipe version in effect that day (a version starting during a day counts for the whole day; the
day ends at midnight in the restaurant's time zone, or UTC when it has none), and
the results are added up per ingredient. Modifiers use each dish's average modifier use per plate
over the 28 days before the forecast starts.

**The band is too wide.** Adding the dishes' P10s (and P90s) assumes every dish has a slow (or busy)
day at once, which rarely happens, so the ingredient's real P10 to P90 range is narrower than shown.
P50 is not affected. A narrower band needs the dishes' joint forecast, which the dish model does not
give; see the Forecasting page on the wiki.

## Coverage

`coverage_service.recipe_coverage` looks at the 28 days up to the last sales day: plates and revenue
of dishes with and without a recipe, and the top 5 dishes without one (most revenue first).
`low_coverage` is true when dishes with a recipe make up under 80% of the revenue (of the plates
when nothing has a price). The Forecast page then warns that amounts may be low. The share is for
the whole restaurant, not per ingredient.

## API

| Endpoint | Who | What |
|---|---|---|
| `GET /api/usage` | owner, kitchen manager | each ingredient's last 30 days of usage, the latest run's 14-day forecast, its top 5 dishes, and the coverage |
| `POST /api/usage/recompute` | owner | recalculate all usage; returns the number of rows saved |

The frontend client is `frontend/src/api/usage.ts`; the page's math is in
`frontend/src/pages/forecast/usageData.ts`.

## Timing a full recalculation

The target is two years of sales in under 60 seconds. With the database running and sales imported,
from `backend/`:

```bash
python scripts/benchmark_usage.py --restaurant <restaurant id> --runs 3
```

It gives every dish without a recipe a made-up one, times the recalculation, and rolls everything
back, so nothing is kept. On 2026-12-09, Mykonos Grill's local data (730 days, 87,525 sale lines,
196 dishes) took 3.93 s at best over 3 runs. The result is also on the Performance page of the wiki.

## Trying it locally

1. Restart the backend so it creates the new tables: `docker compose restart backend`.
2. In Menu Mapping, give 3 to 5 busy dishes a recipe. Saving works out their usage straight away.
3. Run a forecast to get the ingredient forecast, e.g. from `backend/`: `python scripts/forecast_demo.py run --restaurant <id> --start 2025-12-01 --end 2026-11-16`.
4. Open Forecast.
