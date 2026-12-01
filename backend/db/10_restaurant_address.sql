-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Issue #186: the restaurant's address. The vendor marketplace matches vendors to it by
-- postal code and country. Every column stays empty until the restaurant enters its address.
-- Safe to run again: columns and constraints are only added when they are missing.

ALTER TABLE restaurants
    ADD COLUMN IF NOT EXISTS address_line1 VARCHAR(255),
    ADD COLUMN IF NOT EXISTS address_line2 VARCHAR(255),
    ADD COLUMN IF NOT EXISTS city          VARCHAR(100),
    -- State or province code, e.g. FL or QC
    ADD COLUMN IF NOT EXISTS region        VARCHAR(2),
    -- Text, never a number: US ZIP codes can start with 0 (02139)
    ADD COLUMN IF NOT EXISTS postal_code   VARCHAR(10),
    ADD COLUMN IF NOT EXISTS country       VARCHAR(2);

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_restaurants_country') THEN
        ALTER TABLE restaurants ADD CONSTRAINT ck_restaurants_country
            CHECK (country IN ('US', 'CA'));
    END IF;
    -- The required parts are all set or all empty: never half an address.
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_restaurants_address') THEN
        ALTER TABLE restaurants ADD CONSTRAINT ck_restaurants_address CHECK (
            (address_line1 IS NULL AND city IS NULL AND region IS NULL
                AND postal_code IS NULL AND country IS NULL AND address_line2 IS NULL)
            OR (address_line1 IS NOT NULL AND city IS NOT NULL AND region IS NOT NULL
                AND postal_code IS NOT NULL AND country IS NOT NULL)
        );
    END IF;
END $$;
