-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- A restaurant's forecast schedule and the most recent scheduled attempt.
CREATE TABLE IF NOT EXISTS forecast_schedules (
    restaurant_id UUID PRIMARY KEY REFERENCES restaurants(id) ON DELETE CASCADE,
    frequency VARCHAR(10) NOT NULL DEFAULT 'weekly'
        CHECK (frequency IN ('daily', 'weekly')),
    start_day SMALLINT NOT NULL DEFAULT 0 CHECK (start_day BETWEEN 0 AND 6),
    last_attempt_at TIMESTAMPTZ
);
