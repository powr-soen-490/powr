-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Model lifecycle (issue #164): the trained models of a run, the run each restaurant's
-- forecast page shows, and a status for runs the promotion gate turned down.
-- Every script in db/ runs again on each migrate, so each statement here only creates what
-- is missing and never touches data that is already saved.

-- A run the promotion gate refused keeps its forecasts and metrics, as 'rejected'.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'ck_forecast_runs_status'
    ) THEN
        ALTER TABLE forecast_runs DROP CONSTRAINT IF EXISTS forecast_runs_status_check;
        ALTER TABLE forecast_runs ADD CONSTRAINT ck_forecast_runs_status
            CHECK (status IN ('running', 'failed', 'done', 'rejected'));
    END IF;
END
$$;

-- One row per dish of a promoted run: its P10/P50/P90 boosters, saved with XGBoost's
-- save_raw('ubj') and compressed with zlib (about 90 KB each instead of 450 KB). A
-- short-history dish has no boosters: it uses the weekday-average fallback.
CREATE TABLE IF NOT EXISTS forecast_models (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    restaurant_id UUID NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    forecast_run_id UUID NOT NULL,
    pos_item_id VARCHAR(255) NOT NULL,
    item_name VARCHAR(255) NOT NULL,
    feature_names TEXT[] NOT NULL,
    low_confidence BOOLEAN NOT NULL,
    p10 BYTEA,
    p50 BYTEA,
    p90 BYTEA,
    CONSTRAINT ck_forecast_models_boosters CHECK (
        (low_confidence AND p10 IS NULL AND p50 IS NULL AND p90 IS NULL)
        OR (NOT low_confidence AND p10 IS NOT NULL AND p50 IS NOT NULL AND p90 IS NOT NULL)
    ),
    UNIQUE (forecast_run_id, pos_item_id),
    FOREIGN KEY (forecast_run_id, restaurant_id)
        REFERENCES forecast_runs (id, restaurant_id) ON DELETE CASCADE
);

-- The run whose forecasts a restaurant sees. Moving this row is a promotion or a rollback:
-- no redeploy. Without a row, the latest done run is shown, as before this script.
CREATE TABLE IF NOT EXISTS live_forecast_runs (
    restaurant_id UUID PRIMARY KEY REFERENCES restaurants(id) ON DELETE CASCADE,
    forecast_run_id UUID NOT NULL,
    promoted_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (forecast_run_id, restaurant_id)
        REFERENCES forecast_runs (id, restaurant_id) ON DELETE CASCADE
);
