# Temporal Recipe Versioning, Unit Conversion & E2E Seeding Spike (#172)

Findings from the Recipe & Inventory domain architecture spike for **User Story #5** (`#61`, `#63`, `#66`) and **U-S #6** benchmarking.

- **Prototype & migration test:** [`backend/tests/integration/test_temporal_recipe_spike.py`](../../backend/tests/integration/test_temporal_recipe_spike.py)
- **90-day benchmark script:** [`backend/scripts/benchmark_recipe_lookup.py`](../../backend/scripts/benchmark_recipe_lookup.py)

---

## 1. Temporal Recipe Versioning: `tstzrange` + `EXCLUDE USING gist` vs. `effective_from`-Only

### Prototype Pattern Tested
The spike prototype models each version's active window as a half-open PostgreSQL timestamp range (`[effective_from, effective_to)`) using `btree_gist` and an exclusion constraint:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE IF NOT EXISTS spike_recipe_versions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    restaurant_id UUID NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    recipe_id UUID NOT NULL,
    effective_period TSTZRANGE NOT NULL,
    chicken_grams NUMERIC(12, 4) NOT NULL CHECK (chicken_grams > 0),
    CONSTRAINT ck_spike_recipe_versions_bounds CHECK (
        NOT isempty(effective_period)
        AND lower_inc(effective_period)
        AND NOT upper_inc(effective_period)
    ),
    CONSTRAINT ex_spike_recipe_versions_no_overlap EXCLUDE USING gist (
        restaurant_id WITH =,
        recipe_id WITH =,
        effective_period WITH &&
    )
);
```

Saving a new version at `t1` runs inside a single transaction:
1. Close the open version (`upper_inf(effective_period)`) to `tstzrange(lower(effective_period), :t1, '[)')`.
2. Insert the new open interval `tstzrange(:t1, NULL, '[)')`.
3. Point-in-time queries use `effective_period @> :opened_at`, which resolves exact boundary timestamps `t1` deterministically to the new version because `[t0, t1)` excludes `t1` while `[t1, infinity)` includes `t1`.

### Comparison with `backend/db/07_recipes.sql`
`backend/db/07_recipes.sql` uses `effective_from TIMESTAMPTZ NOT NULL` with `UNIQUE (recipe_id, effective_from)` and resolves versions via `WHERE effective_from <= :at ORDER BY effective_from DESC LIMIT 1`.

| Dimension | `effective_from`-Only (`07_recipes.sql`) | `tstzrange` + `EXCLUDE USING gist` (Prototype) |
|---|---|---|
| **Overlap protection** | Prevents identical `effective_from`; relies on service logic to order versions. | Enforces zero overlapping intervals per `(restaurant_id, recipe_id)` in PostgreSQL (`23P01 exclusion_violation`). |
| **Updating scheduled versions** | Simple (`DELETE ... WHERE effective_from >= :start` + `INSERT`). | Requires closing/reopening adjacent ranges inside one transaction when replacing scheduled versions. |
| **Multi-sale historical join** | `LATERAL (... ORDER BY effective_from DESC LIMIT 1)` forces per-row nested-loop probes (see benchmark below). | `effective_period @> o.opened_at` is a single relational join predicate, allowing Hash Joins on large rollups. |
| **Tenant isolation** | `restaurant_id` included in query filter and composite FK. | `restaurant_id WITH =` included directly in the GiST exclusion index. |

**Takeaway:** Keep `07_recipes.sql`'s `effective_from` write path if scheduled-version replacement simplicity is preferred, **or** adopt `tstzrange` + `EXCLUDE USING gist` when strict DB-level interval guarantees are needed. Either way, historical 90-day rollups should avoid correlated `LATERAL` lookups (see Section 2).

---

## 2. 90-Day POS Sales Benchmark (`EXPLAIN ANALYZE`)

Dataset seeded by `python3 -m scripts.benchmark_recipe_lookup` in a throwaway PostgreSQL 16 database (`2` tenants × `22,500` `sales_orders`, `67,500` `sales_order_lines`, `40` `menu_items`, `5` recipe versions/item across 90 days; all three queries verified identical `total_used = 12150000.00000000`):

| Strategy | Execution Time | Planning Time | Shared Buffers | Dominant Plan Choice |
|---|---|---|---|---|
| **A. Baseline `07_recipes.sql`** (`LATERAL effective_from <= o.opened_at`) | **1,026.209 ms** | 5.905 ms | `608,949` hits | Nested Loop (67,500× `Bitmap Index Scan` + `Bitmap Heap Scan` + `Sort` on `recipe_versions`) |
| **B. Indexed `effective_from DESC`** (`(restaurant_id, recipe_id, effective_from DESC)` + `(restaurant_id, opened_at)`) | **487.108 ms** | 3.772 ms | `608,946` hits, `3` reads | Nested Loop (67,500× single-row `Index Scan` on `idx_recipe_versions_lookup`, eliminating sort/heap bitmap) |
| **C. `tstzrange` + GiST** (`sv.effective_period @> o.opened_at`) | **97.550 ms** | 2.597 ms | `2,799` hits | **Parallel Hash Join** across `sales_orders`, `sales_order_lines`, `menu_items`, and hashed `spike_recipe_versions` |

### Key Indexing & Query Findings (for `U-S #6`)
1. **Why Strategy C is ~10.5× faster than Baseline A and uses ~217× fewer buffer hits:** `effective_period @> o.opened_at` avoids a correlated `LATERAL ... LIMIT 1` subquery, letting the planner hash the small `recipes` + `recipe_versions` set (`200` rows) once and stream `sales_order_lines` in parallel.
2. **Adding `(restaurant_id, recipe_id, effective_from DESC)`** halves `LATERAL` runtime (`1,026 ms` → `487 ms`) by turning each probe into a 1-row descending index lookup, and directly accelerates `recipe_repository.version_at` / `coverage_repository`.
3. **For `07_recipes.sql` historical rollups in U-S #6:** Building a small CTE with `lead(effective_from) OVER (PARTITION BY recipe_id ORDER BY effective_from)` to materialize `[effective_from, next_effective_from)` per recipe before joining `sales_orders` unlocks the same Hash Join plan as Strategy C without altering `07_recipes.sql`.

---

## 3. Python `Decimal` & Base-Unit Conversion Edge Cases (`#61`, `#63`, `#66`)

Audited against [`backend/app/core/units.py`](../../backend/app/core/units.py), [`backend/app/modules/recipes/ingredient_service.py`](../../backend/app/modules/recipes/ingredient_service.py), and [`backend/app/modules/recipes/recipe_service.py`](../../backend/app/modules/recipes/recipe_service.py):

1. **Exact `Decimal` Factors Avoid Float Drift:** `UNITS` defines exact decimal constants (`lb = 453.59237 g`, `oz = 28.349523125 g`, `cup = 236.5882365 ml`, `dozen = 12 each`). Converting `1 lb → g` yields `Decimal('453.59237')` with zero binary floating-point error.
2. **Non-Terminating Reverse Conversions:** Converting from base units to imperial/volume units (e.g., `convert(Decimal('100'), 'g', 'oz')`) triggers `Decimal` division at Python's default 28-digit precision (`3.527396194958041291567580822`). Display/cost layers must quantize explicitly rather than relying on raw division strings.
3. **Sub-`0.0001` Quantization Underflow:** `to_base(...)` quantizes to `BASE_QUANTITY_STEP = Decimal('0.0001')` (`NUMERIC(12, 4)`). Entering `0.00004 g` quantizes to `0.0000` and raises `InvalidQuantityError` (`"0.00004 g of Saffron is too small to store."`), whereas `0.00004 kg` converts to `0.0400 g` and succeeds.
4. **Upper-Bound `NUMERIC(12, 4)` Overflow Risk:** `recipe_lines.quantity` and `entered_quantity` use `NUMERIC(12, 4)` (max `99,999,999.9999`). Large valid inputs such as `to_base(Decimal('100000'), 'kg', 'g', ...)` produce `Decimal('100000000.0000')`, which passes domain conversion (`> 0`) and would fail at PostgreSQL `INSERT` unless bounded at the Pydantic schema (`lt=100_000_000`) or service layer.
5. **Domain Validation Rules:**
   - Cross-kind conversions (`ml` for a `mass` ingredient) raise `IncompatibleUnitsError` naming the ingredient.
   - Zero/negative quantities are rejected by Pydantic/SQL `CHECK (quantity > 0)` and `to_base` (`<= 0`).
   - Duplicate ingredient lines in the same recipe version (even across different units, e.g., `30 g` + `1 oz` of Feta) and duplicate `(menu_modifier_id, ingredient_id)` pairs are rejected by `base_lines` / `base_modifier_lines`.
   - `same_content` compares converted base quantities (`60 g` == `0.06 kg`), preventing redundant versions when only display units change.

---

## 4. Repeatable Multi-Tenant Playwright E2E Seeding Steps (`#66`)

Audited against [`backend/tests/e2e_server.py`](../../backend/tests/e2e_server.py) and [`e2e/auth.ts`](../../e2e/auth.ts):

1. **Per-Run Clean Slate:** `playwright.config.ts` launches `python -m tests.e2e_server` on port `8001`, which drops and recreates `<database>_e2e` (`powr_dev_e2e`) and runs `migrate_up()` on every Playwright run.
2. **Parallel Worker Tenant Isolation:** Each spec calls `newOwner()` + `signUp(page, owner)` (`owner-<uuid>@example.com`), creating an isolated `restaurant_id` and session cookie with zero cross-test interference.
3. **Why API-Only Seeding Is Insufficient for Menu Mapping:** `ingredients`, `vendors`, and `recipes` have authenticated REST endpoints (`/api/ingredients`, `/api/vendors`, `/api/menu-items/{id}/recipe`), **but `menu_items` and `menu_modifiers` have no public creation endpoint** (they are populated only by POS import).
4. **Recommended Seeding Pattern for `#66` Recipe Mapping E2E Specs:**
   - **Step 1 (UI / API Auth):** Sign up a fresh owner in the test (`signUp(page, owner)`) and read their `restaurant_id` from `GET /api/auth/me` (or signup response).
   - **Step 2 (Deterministic Menu Seed):** Insert test `menu_items` and `menu_modifiers` scoped to that `restaurant_id` (either via a lightweight `e2e`-only seed script/CLI invoked by the Playwright test fixture against `powr_dev_e2e`, or via recorded Toast import mode using `TOAST_USE_RECORDED_DATA=true`), using `ON CONFLICT (restaurant_id, provider, pos_item_id) DO NOTHING`.
   - **Step 3 (API Domain Setup & UI Assertions):** Create ingredients/vendors through the authenticated browser/request context (`POST /api/ingredients`) so CSRF/session cookies and validation match production, then drive the Menu Mapping UI to save a recipe, edit it, and assert version history and validation error messages.
