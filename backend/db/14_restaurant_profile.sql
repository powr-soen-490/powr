-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Issue #205: the restaurant's phone number, time zone and currency, when its onboarding
-- finished, and when it was archived. The address is in 10_restaurant_address.sql.
-- Every column stays empty for restaurants created before these existed.
-- Archiving sets archived_at and never deletes: the restaurant's data stays in the database,
-- but the API no longer reads or changes it.
-- Phone numbers are personal data: never log them or put them in error messages.
-- Safe to run again: columns and constraints are only added when they are missing.
-- Undo with: python -m app.core.database down (from backend/)

ALTER TABLE restaurants
    ADD COLUMN IF NOT EXISTS phone_number            VARCHAR(30),
    -- IANA time zone name, e.g. America/Toronto. The backend checks it against zoneinfo.
    ADD COLUMN IF NOT EXISTS time_zone               VARCHAR(64),
    -- ISO 4217 code, e.g. CAD. The backend checks it against the list of active codes.
    ADD COLUMN IF NOT EXISTS currency                VARCHAR(3),
    ADD COLUMN IF NOT EXISTS onboarding_completed_at TIMESTAMP WITH TIME ZONE,
    ADD COLUMN IF NOT EXISTS archived_at             TIMESTAMP WITH TIME ZONE;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_restaurants_currency') THEN
        ALTER TABLE restaurants ADD CONSTRAINT ck_restaurants_currency
            CHECK (currency ~ '^[A-Z]{3}$');
    END IF;
END $$;
