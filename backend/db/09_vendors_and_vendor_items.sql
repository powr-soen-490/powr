-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated

-- Extend vendors; old per-ingredient columns kept until migration 10 removes them.
ALTER TABLE vendors
    ADD COLUMN IF NOT EXISTS contact_phone     VARCHAR(50),
    ADD COLUMN IF NOT EXISTS delivery_weekdays INTEGER[] NOT NULL DEFAULT ARRAY[]::INTEGER[],
    ADD COLUMN IF NOT EXISTS order_cutoff_time TIME,
    ADD COLUMN IF NOT EXISTS source            VARCHAR(50) NOT NULL DEFAULT 'manual';

CREATE TABLE IF NOT EXISTS vendor_items (
    id                  UUID           PRIMARY KEY DEFAULT uuid_generate_v4(),
    restaurant_id       UUID           NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    vendor_id           UUID           NOT NULL REFERENCES vendors(id)     ON DELETE CASCADE,
    ingredient_id       UUID           NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    pack_description    VARCHAR(255)   NOT NULL,
    -- stored in the ingredient's base unit (g, mL, each …)
    pack_size_base_unit NUMERIC(14, 4) NOT NULL CHECK (pack_size_base_unit > 0),
    price_per_pack      NUMERIC(10, 2) NOT NULL CHECK (price_per_pack >= 0),
    is_preferred        BOOLEAN        NOT NULL DEFAULT FALSE,
    created_at          TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- at most one preferred vendor per ingredient per restaurant
CREATE UNIQUE INDEX IF NOT EXISTS uq_preferred_vendor_per_ingredient
    ON vendor_items (restaurant_id, ingredient_id)
    WHERE is_preferred = TRUE;

-- one vendor item entry per vendor + ingredient per restaurant
CREATE UNIQUE INDEX IF NOT EXISTS uq_vendor_item_per_vendor_ingredient
    ON vendor_items (restaurant_id, vendor_id, ingredient_id);

CREATE INDEX IF NOT EXISTS idx_vendor_items_vendor_id
    ON vendor_items (restaurant_id, vendor_id);

CREATE INDEX IF NOT EXISTS idx_vendor_items_ingredient_id
    ON vendor_items (restaurant_id, ingredient_id);
