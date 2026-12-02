-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Issue #186: the vendor marketplace catalog, and the links from a restaurant's own vendors
-- back to the marketplace entries they were copied from.
--
-- The catalog is shared by every restaurant, so its tables have no restaurant_id; users only
-- read them. "Add to my vendors" copies a marketplace vendor into the restaurant's own
-- vendors and vendor_items, which do have a restaurant_id.
-- The catalog's contents come from 12_marketplace_seed.sql.
-- Safe to run again: everything is only created when it is missing.

-- 1. Vendors in the catalog
CREATE TABLE IF NOT EXISTS marketplace_vendors (
    id                       UUID          PRIMARY KEY DEFAULT uuid_generate_v4(),
    -- Stable key the seed uses to update a vendor instead of adding it twice
    slug                     VARCHAR(100)  NOT NULL UNIQUE,
    name                     VARCHAR(255)  NOT NULL,
    description              VARCHAR(500),
    contact_email            VARCHAR(255),
    contact_phone            VARCHAR(50),
    city                     VARCHAR(100)  NOT NULL,
    region                   VARCHAR(2)    NOT NULL,
    country                  VARCHAR(2)    NOT NULL CHECK (country IN ('US', 'CA')),
    -- The vendor delivers to restaurants whose postal code starts with one of these
    -- (e.g. 334 = the Palm Beach area). Same standard form as restaurants.postal_code.
    delivery_postal_prefixes TEXT[]        NOT NULL CHECK (cardinality(delivery_postal_prefixes) > 0),
    -- 0 = Monday ... 6 = Sunday, like vendors.delivery_weekdays
    delivery_weekdays        INTEGER[]     NOT NULL CHECK (
        cardinality(delivery_weekdays) > 0 AND delivery_weekdays <@ ARRAY[0, 1, 2, 3, 4, 5, 6]
    ),
    order_minimum_amount     NUMERIC(10, 2) CHECK (order_minimum_amount >= 0),
    created_at               TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at               TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2. What each catalog vendor sells, at what price, and where that price came from
CREATE TABLE IF NOT EXISTS marketplace_products (
    id                    UUID           PRIMARY KEY DEFAULT uuid_generate_v4(),
    marketplace_vendor_id UUID           NOT NULL REFERENCES marketplace_vendors(id) ON DELETE CASCADE,
    -- Stable key within the vendor, used by the seed
    sku                   VARCHAR(100)   NOT NULL,
    -- Plain ingredient name used to search and to match a restaurant's ingredient (e.g. Feta)
    ingredient_name       VARCHAR(255)   NOT NULL,
    product_name          VARCHAR(255)   NOT NULL,
    -- Same kinds as ingredients.kind: mass is stored in g, volume in ml, count in each
    kind                  VARCHAR(10)    NOT NULL CHECK (kind IN ('mass', 'volume', 'count')),
    pack_description      VARCHAR(255)   NOT NULL,
    pack_size_base_unit   NUMERIC(14, 4) NOT NULL CHECK (pack_size_base_unit > 0),
    price_per_pack        NUMERIC(10, 2) NOT NULL CHECK (price_per_pack >= 0),
    price_source          VARCHAR(255)   NOT NULL,
    -- Prices older than 30 days are shown as stale
    price_updated_at      TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at            TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at            TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (marketplace_vendor_id, sku)
);

-- Searches use ILIKE '%query%', which a plain index cannot help with (a pg_trgm GIN index
-- would, if the catalog ever grows enough to need one). This one was never used, so it is
-- dropped from databases that already have it.
DROP INDEX IF EXISTS idx_marketplace_products_ingredient;

-- 3. Reference prices (e.g. USDA wholesale market prices). They are benchmarks, not quotes:
-- no vendor sells at them, so they can never be added to a restaurant's vendors.
CREATE TABLE IF NOT EXISTS marketplace_reference_prices (
    id                  UUID           PRIMARY KEY DEFAULT uuid_generate_v4(),
    slug                VARCHAR(100)   NOT NULL UNIQUE,
    ingredient_name     VARCHAR(255)   NOT NULL,
    description         VARCHAR(255)   NOT NULL,
    kind                VARCHAR(10)    NOT NULL CHECK (kind IN ('mass', 'volume', 'count')),
    pack_description    VARCHAR(255)   NOT NULL,
    pack_size_base_unit NUMERIC(14, 4) NOT NULL CHECK (pack_size_base_unit > 0),
    price_low           NUMERIC(10, 2) NOT NULL CHECK (price_low >= 0),
    price_high          NUMERIC(10, 2) NOT NULL,
    market_name         VARCHAR(255)   NOT NULL,
    -- Shown to restaurants in this state or province
    region              VARCHAR(2)     NOT NULL,
    country             VARCHAR(2)     NOT NULL CHECK (country IN ('US', 'CA')),
    source              VARCHAR(255)   NOT NULL,
    reported_on         DATE           NOT NULL,
    created_at          TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (price_high >= price_low)
);

CREATE INDEX IF NOT EXISTS idx_marketplace_reference_prices_ingredient
    ON marketplace_reference_prices (lower(ingredient_name));

-- 4. Links from a restaurant's own vendors to the marketplace. A copy keeps working if the
-- marketplace entry is removed: the link just becomes empty.
ALTER TABLE vendors
    ADD COLUMN IF NOT EXISTS marketplace_vendor_id UUID
        REFERENCES marketplace_vendors(id) ON DELETE SET NULL;

-- A restaurant adds each marketplace vendor at most once
CREATE UNIQUE INDEX IF NOT EXISTS uq_vendors_marketplace_vendor
    ON vendors (restaurant_id, marketplace_vendor_id)
    WHERE marketplace_vendor_id IS NOT NULL;

ALTER TABLE vendor_items
    ADD COLUMN IF NOT EXISTS marketplace_product_id UUID
        REFERENCES marketplace_products(id) ON DELETE SET NULL,
    -- The marketplace price when it was last copied or reviewed. The marketplace price
    -- "changed" when it differs from this, even if the restaurant set its own price.
    ADD COLUMN IF NOT EXISTS marketplace_price_seen NUMERIC(10, 2),
    -- The marketplace pack size (base unit) seen at the same moment. A new pack at the same
    -- price changes the price per kg, so it counts as a change too.
    ADD COLUMN IF NOT EXISTS marketplace_pack_seen NUMERIC(14, 4);

-- Items copied before marketplace_pack_seen existed saw their own pack, which was the
-- marketplace's when copied. Safe to run again: only empty values are filled.
UPDATE vendor_items
SET marketplace_pack_seen = pack_size_base_unit
WHERE marketplace_product_id IS NOT NULL AND marketplace_pack_seen IS NULL;
