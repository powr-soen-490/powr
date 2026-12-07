-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Forecast runs and their per-dish forecasts (issue #183).
-- Every script in db/ runs again on each migrate, so each statement here only creates what
-- is missing and never touches data that is already saved.

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- One row per training run: what was trained, on which days, with which settings, and how
-- well its backtest did. A run is saved as running first, so a failed run is still recorded.
CREATE TABLE IF NOT EXISTS forecast_runs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    restaurant_id UUID NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    provider VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'failed', 'done')),
    model_version VARCHAR(100) NOT NULL,
    -- XGBoost parameters and the boost-round count the run used
    hyperparameters JSONB NOT NULL,
    training_start DATE NOT NULL,
    training_end DATE NOT NULL,  -- forecasts start the day after
    -- backtest results, e.g. {"wape": "0.21", "seasonal_naive_wape": "0.27", ...}; decimals
    -- are stored as strings so they stay exact
    metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
    error TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMP WITH TIME ZONE,
    CHECK (training_start <= training_end),
    UNIQUE (id, restaurant_id)  -- lets forecasts check they belong to the same restaurant
);

-- One row per dish per forecast day of a run. Dishes are identified like the sales they
-- were trained on: by the POS item ID, with the name kept so old forecasts stay readable.
CREATE TABLE IF NOT EXISTS dish_forecasts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    restaurant_id UUID NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    forecast_run_id UUID NOT NULL,
    pos_item_id VARCHAR(255) NOT NULL,
    item_name VARCHAR(255) NOT NULL,
    business_date DATE NOT NULL,
    p10 NUMERIC(12, 4) NOT NULL,
    p50 NUMERIC(12, 4) NOT NULL,
    p90 NUMERIC(12, 4) NOT NULL,
    -- true when the dish had under 8 weeks of history and used the weekday-average fallback
    low_confidence BOOLEAN NOT NULL DEFAULT false,
    CONSTRAINT ck_dish_forecasts_quantiles CHECK (0 <= p10 AND p10 <= p50 AND p50 <= p90),
    UNIQUE (forecast_run_id, pos_item_id, business_date),
    -- A forecast can only belong to a run of the same restaurant.
    FOREIGN KEY (forecast_run_id, restaurant_id)
        REFERENCES forecast_runs (id, restaurant_id) ON DELETE CASCADE
);

-- The latest run of a restaurant, and one dish's forecasts across runs.
CREATE INDEX IF NOT EXISTS idx_forecast_runs_latest
    ON forecast_runs (restaurant_id, provider, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_dish_forecasts_item_date
    ON dish_forecasts (restaurant_id, pos_item_id, business_date);
