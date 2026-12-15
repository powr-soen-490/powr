-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Issue #234: what an owner tells the powr team when asking for access on the landing page.
-- Owner invites and kitchen-manager requests leave these NULL.
-- Safe to run again: the columns are only added when missing.
-- Undone with access_requests itself: python -m app.core.database down (from backend/)

ALTER TABLE access_requests
    ADD COLUMN IF NOT EXISTS requester_name VARCHAR(200),
    ADD COLUMN IF NOT EXISTS restaurant_name VARCHAR(200),
    ADD COLUMN IF NOT EXISTS city VARCHAR(100),
    ADD COLUMN IF NOT EXISTS pos VARCHAR(20),
    ADD COLUMN IF NOT EXISTS website VARCHAR(500),
    ADD COLUMN IF NOT EXISTS note TEXT;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'access_requests_pos'
    ) THEN
        ALTER TABLE access_requests ADD CONSTRAINT access_requests_pos
            CHECK (pos IS NULL OR pos IN ('toast', 'other'));
    END IF;
END $$;
