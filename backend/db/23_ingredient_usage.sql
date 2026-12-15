-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Ingredient usage (issue #184): how much of each ingredient the restaurant used, worked out
-- from its sales and recipes, and how much it will need, worked out from the dish forecast.
-- Quantities are in the ingredient's base unit (g, ml or each).

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- One row per business day, dish and ingredient. Keeping the dish lets a recipe change redo
-- only that dish's rows, and shows which dishes an ingredient goes into.
CREATE TABLE IF NOT EXISTS ingredient_usage (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    restaurant_id UUID NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    business_date DATE NOT NULL,
    menu_item_id UUID NOT NULL,
    ingredient_id UUID NOT NULL,
    quantity NUMERIC(14, 4) NOT NULL CHECK (quantity >= 0),
    computed_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (restaurant_id, business_date, menu_item_id, ingredient_id),
    FOREIGN KEY (menu_item_id, restaurant_id)
        REFERENCES menu_items (id, restaurant_id) ON DELETE CASCADE,
    FOREIGN KEY (ingredient_id, restaurant_id) REFERENCES ingredients (id, restaurant_id)
);

-- One row per forecast run, ingredient and day: the dish forecast's P10, P50 and P90 turned
-- into ingredient quantities and added up over every dish that uses the ingredient.
CREATE TABLE IF NOT EXISTS ingredient_forecasts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    restaurant_id UUID NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    forecast_run_id UUID NOT NULL,
    ingredient_id UUID NOT NULL,
    business_date DATE NOT NULL,
    p10 NUMERIC(14, 4) NOT NULL,
    p50 NUMERIC(14, 4) NOT NULL,
    p90 NUMERIC(14, 4) NOT NULL,
    CONSTRAINT ck_ingredient_forecasts_quantiles CHECK (0 <= p10 AND p10 <= p50 AND p50 <= p90),
    UNIQUE (forecast_run_id, ingredient_id, business_date),
    FOREIGN KEY (forecast_run_id, restaurant_id)
        REFERENCES forecast_runs (id, restaurant_id) ON DELETE CASCADE,
    FOREIGN KEY (ingredient_id, restaurant_id) REFERENCES ingredients (id, restaurant_id)
);

-- The Forecast page reads one ingredient's days; recomputing a dish deletes its rows.
CREATE INDEX IF NOT EXISTS idx_ingredient_usage_ingredient_date
    ON ingredient_usage (restaurant_id, ingredient_id, business_date);
CREATE INDEX IF NOT EXISTS idx_ingredient_usage_item_date
    ON ingredient_usage (restaurant_id, menu_item_id, business_date);
CREATE INDEX IF NOT EXISTS idx_ingredient_forecasts_ingredient_date
    ON ingredient_forecasts (restaurant_id, ingredient_id, business_date);
