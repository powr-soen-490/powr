-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Issue #186: the vendor marketplace catalog. Read this before changing it; the full guide,
-- including how to refresh the USDA prices, is docs/integrations/vendor-marketplace.md.
--
-- WHERE THE DATA COMES FROM
-- * Vendors and their products are SAMPLE DATA: the vendors are made up, phone numbers use the
--   fictional 555-01xx range and emails use example.com. No real business is named, so the
--   demo never shows a real company with a price it did not quote. Every product says so in
--   price_source.
-- * Produce prices (tomatoes, onions, lemons, herbs...) are realistic: USDA's real Miami
--   terminal market price for the same pack, plus a typical 25-35% distributor markup.
--   Other prices (feta, lamb, olive oil...) are realistic estimates.
-- * Reference prices (marketplace_reference_prices) are REAL: copied by hand from USDA AMS
--   Market News, Miami Terminal Market reports of 2026-12-01 (MH_FV010 fruit, MH_FV020
--   vegetables, MH_FV030 onions and potatoes) at https://mymarketnews.ams.usda.gov. Only packs
--   with a stated weight or count are used, so a price per kg or per each can be worked out.
-- * Google Places is NOT used: its terms only allow storing place IDs, not names or phones.
--
-- HOW DATES WORK
-- * A sample product's price is dated days_ago days before the script FIRST adds it, or
--   before the run that changes its price or pack. Runs that change nothing leave every row
--   and date alone, so "Updated <date>" is when the price really changed. One product
--   (Biscayne's rice) is 45 days old on purpose, to show the "stale" label (prices older
--   than 30 days). On a long-lived database (staging) the others go stale after 30 days
--   without a change too, as a real catalog would; changing a price here refreshes its date.
-- * Reference prices keep their real report date, so they do become stale over time. That is
--   correct: refresh them from the USDA reports (see the steps below).
--
-- HOW TO CHANGE IT
-- * This script runs on every backend start, like every script in db/. Rows are matched by
--   slug (vendors, reference prices) or by vendor + sku (products) and updated in place, so
--   editing a value here and restarting changes it everywhere. Rows that did not change are
--   not written.
-- * It runs in every environment on purpose: until real vendors join (spike #185), this
--   curated catalog IS the marketplace, and the capstone demo runs on staging. Every sample
--   row is labelled "Sample data" for users. Before a production launch with real vendors,
--   gate or remove the sample vendors.
-- * Changing a product's price makes restaurants that copied it see "marketplace price
--   changed" (vendor_items.marketplace_price_seen), which is how that feature is demoed.
-- * Removing a row here does NOT delete it from existing databases; delete it explicitly.
-- * Keep every vendor in the same standard postal form as restaurants.postal_code. US
--   prefixes have 3 digits: 334 = Palm Beach County area, 330/333 = Broward, 330/331 = Miami.
-- * Weights: 1 lb = 453.5924 g, so 25 lb = 11339.8093 g and 50 lb = 22679.6185 g.

-- 1. Vendors (sample data)
INSERT INTO marketplace_vendors (
    slug, name, description, contact_email, contact_phone, city, region, country,
    delivery_postal_prefixes, delivery_weekdays, order_minimum_amount
)
VALUES
    ('sunshine-coast-produce', 'Sunshine Coast Produce',
     'Fresh fruit, vegetables and herbs, bought daily at the Miami terminal market.',
     'orders@sunshinecoastproduce.example', '(954) 555-0131', 'Pompano Beach', 'FL', 'US',
     '{330,333,334}', '{0,1,2,3,4,5}', 150.00),
    ('palm-beach-fresh', 'Palm Beach Fresh & Dairy',
     'Produce, dairy and eggs for Palm Beach County restaurants.',
     'sales@palmbeachfresh.example', '(561) 555-0148', 'West Palm Beach', 'FL', 'US',
     '{334}', '{1,3,5}', 100.00),
    ('aegean-imports', 'Aegean Imports Wholesale',
     'Greek and Mediterranean specialties: feta, olives, olive oil, grape leaves and pita.',
     'orders@aegeanimports.example', '(954) 555-0163', 'Fort Lauderdale', 'FL', 'US',
     '{330,333,334}', '{0,2,4}', 250.00),
    ('gulfstream-meats', 'Gulfstream Meats & Poultry',
     'Lamb, beef and poultry cut for restaurants.',
     'orders@gulfstreammeats.example', '(305) 555-0177', 'Hialeah', 'FL', 'US',
     '{330,331,333,334}', '{0,1,2,3,4}', 300.00),
    ('everglades-dairy', 'Everglades Dairy & Eggs',
     'Cheese, yogurt and eggs from Florida farms. Delivers to Broward and Miami-Dade only.',
     'hello@evergladesdairy.example', '(954) 555-0119', 'Davie', 'FL', 'US',
     '{330,333}', '{1,4}', 200.00),
    ('biscayne-kitchen', 'Biscayne Kitchen Supply',
     'Broadline supplier: dry goods, dairy, oils, poultry and produce.',
     'orders@biscaynekitchen.example', '(305) 555-0185', 'Miami', 'FL', 'US',
     '{330,331,333,334}', '{0,3}', 400.00)
ON CONFLICT (slug) DO UPDATE SET
    name = EXCLUDED.name,
    description = EXCLUDED.description,
    contact_email = EXCLUDED.contact_email,
    contact_phone = EXCLUDED.contact_phone,
    city = EXCLUDED.city,
    region = EXCLUDED.region,
    country = EXCLUDED.country,
    delivery_postal_prefixes = EXCLUDED.delivery_postal_prefixes,
    delivery_weekdays = EXCLUDED.delivery_weekdays,
    order_minimum_amount = EXCLUDED.order_minimum_amount,
    updated_at = now()
-- Only rows whose values changed are written, so updated_at shows real changes
WHERE (marketplace_vendors.name, marketplace_vendors.description,
       marketplace_vendors.contact_email, marketplace_vendors.contact_phone,
       marketplace_vendors.city, marketplace_vendors.region, marketplace_vendors.country,
       marketplace_vendors.delivery_postal_prefixes, marketplace_vendors.delivery_weekdays,
       marketplace_vendors.order_minimum_amount)
    IS DISTINCT FROM
      (EXCLUDED.name, EXCLUDED.description, EXCLUDED.contact_email, EXCLUDED.contact_phone,
       EXCLUDED.city, EXCLUDED.region, EXCLUDED.country, EXCLUDED.delivery_postal_prefixes,
       EXCLUDED.delivery_weekdays, EXCLUDED.order_minimum_amount);

-- 2. Products (sample data). pack_size is in the base unit of the kind: g, ml or each.
INSERT INTO marketplace_products (
    marketplace_vendor_id, sku, ingredient_name, product_name, kind, pack_description,
    pack_size_base_unit, price_per_pack, price_source, price_updated_at
)
SELECT v.id, p.sku, p.ingredient_name, p.product_name, p.kind, p.pack_description,
       p.pack_size, p.price,
       -- One wording per source type, so every product of a type says the same thing
       CASE p.source_type
           WHEN 'usda' THEN 'Sample data, based on USDA Miami terminal prices of 2026-12-01'
           ELSE 'Sample data'
       END,
       now() - make_interval(days => p.days_ago)
FROM (
    VALUES
    -- Sunshine Coast Produce: USDA Miami 2026-12-01 + markup
    ('sunshine-coast-produce', 'tomatoes-25lb', 'Tomatoes', 'Vine-ripe tomatoes, 5x6',
     'mass', '25 lb carton', 11339.8093, 55.00, 'usda', 1),
    ('sunshine-coast-produce', 'roma-25lb', 'Roma tomatoes', 'Roma tomatoes, large',
     'mass', '25 lb carton', 11339.8093, 47.00, 'usda', 1),
    ('sunshine-coast-produce', 'cucumbers-bushel', 'Cucumbers', 'Cucumbers, large',
     'mass', '1 1/9 bushel carton, about 55 lb', 24947.5804, 36.00, 'usda', 1),
    ('sunshine-coast-produce', 'red-onions-25lb', 'Red onions', 'Red onions, jumbo',
     'mass', '25 lb sack', 11339.8093, 24.00, 'usda', 2),
    ('sunshine-coast-produce', 'potatoes-50lb', 'Potatoes', 'Russet potatoes, 70 count',
     'mass', '50 lb carton', 22679.6185, 46.00, 'usda', 2),
    ('sunshine-coast-produce', 'carrots-50lb', 'Carrots', 'Carrots, jumbo',
     'mass', '50 lb sack', 22679.6185, 29.00, 'usda', 2),
    ('sunshine-coast-produce', 'lemons-17kg', 'Lemons', 'Lemons, 140 count',
     'mass', '17 kg carton', 17000, 37.50, 'usda', 1),
    ('sunshine-coast-produce', 'limes-40lb', 'Limes', 'Seedless limes, 175 count',
     'mass', '40 lb carton', 18143.6948, 55.00, 'usda', 1),
    ('sunshine-coast-produce', 'romaine-24', 'Romaine lettuce', 'Romaine lettuce',
     'count', 'Carton of 24 heads', 24, 40.00, 'usda', 1),
    ('sunshine-coast-produce', 'parsley-60', 'Parsley', 'Flat-leaf parsley',
     'count', 'Carton of 60 bunches', 60, 46.00, 'usda', 1),
    ('sunshine-coast-produce', 'dill-1lb', 'Dill', 'Fresh dill',
     'mass', '1 lb bag', 453.5924, 7.50, 'usda', 1),
    -- Palm Beach Fresh & Dairy
    ('palm-beach-fresh', 'tomatoes-25lb', 'Tomatoes', 'Vine-ripe tomatoes, 5x6',
     'mass', '25 lb carton', 11339.8093, 52.50, 'usda', 3),
    ('palm-beach-fresh', 'cucumbers-bushel', 'Cucumbers', 'Cucumbers, large',
     'mass', '1 1/9 bushel carton, about 55 lb', 24947.5804, 34.50, 'usda', 3),
    ('palm-beach-fresh', 'red-onions-25lb', 'Red onions', 'Red onions, jumbo',
     'mass', '25 lb sack', 11339.8093, 23.00, 'usda', 3),
    ('palm-beach-fresh', 'lemons-17kg', 'Lemons', 'Lemons, 140 count',
     'mass', '17 kg carton', 17000, 39.00, 'usda', 3),
    ('palm-beach-fresh', 'spinach-4lb', 'Spinach', 'Flat-leaf spinach',
     'mass', '4 lb carton', 1814.3695, 19.50, 'usda', 3),
    ('palm-beach-fresh', 'mint-1lb', 'Mint', 'Fresh mint',
     'mass', '1 lb bag', 453.5924, 6.50, 'usda', 3),
    ('palm-beach-fresh', 'oregano-1lb', 'Oregano', 'Fresh oregano',
     'mass', '1 lb bag', 453.5924, 9.75, 'usda', 3),
    ('palm-beach-fresh', 'feta-4kg', 'Feta', 'Feta in brine',
     'mass', '4 kg pail', 4000, 50.00, 'sample', 4),
    ('palm-beach-fresh', 'greek-yogurt-5kg', 'Greek yogurt', 'Plain Greek yogurt, 2%',
     'mass', '5 kg tub', 5000, 29.00, 'sample', 4),
    ('palm-beach-fresh', 'eggs-180', 'Eggs', 'Large eggs',
     'count', 'Case of 15 dozen', 180, 52.00, 'sample', 4),
    -- Aegean Imports Wholesale
    ('aegean-imports', 'feta-2kg', 'Feta', 'Greek PDO feta, barrel-aged',
     'mass', '2 kg tub', 2000, 27.80, 'sample', 5),
    ('aegean-imports', 'kalamata-2kg', 'Kalamata olives', 'Kalamata olives, pitted',
     'mass', '2 kg tin', 2000, 21.50, 'sample', 5),
    ('aegean-imports', 'olive-oil-3l', 'Olive oil', 'Greek extra virgin olive oil',
     'volume', '3 L tin', 3000, 36.00, 'sample', 5),
    ('aegean-imports', 'grape-leaves-1kg', 'Grape leaves', 'Grape leaves in brine',
     'mass', '1 kg jar', 1000, 11.25, 'sample', 5),
    ('aegean-imports', 'pita-24', 'Pita', 'Greek-style pita, 7 inch',
     'count', 'Pack of 24', 24, 8.40, 'sample', 5),
    ('aegean-imports', 'greek-yogurt-5kg', 'Greek yogurt', 'Strained Greek yogurt, 10%',
     'mass', '5 kg tub', 5000, 33.50, 'sample', 5),
    ('aegean-imports', 'dried-oregano-500g', 'Dried oregano', 'Greek dried oregano',
     'mass', '500 g bag', 500, 9.80, 'sample', 5),
    -- Gulfstream Meats & Poultry
    ('gulfstream-meats', 'lamb-leg-5kg', 'Lamb leg', 'Bone-in lamb leg',
     'mass', '5 kg case', 5000, 56.50, 'sample', 2),
    ('gulfstream-meats', 'chicken-thigh-5kg', 'Chicken thigh', 'Boneless skinless chicken thigh',
     'mass', '5 kg case', 5000, 26.00, 'sample', 2),
    ('gulfstream-meats', 'ground-beef-5kg', 'Ground beef', 'Ground beef 80/20',
     'mass', '5 kg case', 5000, 41.00, 'sample', 2),
    -- Everglades Dairy & Eggs (does not deliver to 334, so Boca Raton restaurants never see it)
    ('everglades-dairy', 'feta-4kg', 'Feta', 'Domestic feta block',
     'mass', '4 kg pail', 4000, 43.60, 'sample', 6),
    ('everglades-dairy', 'greek-yogurt-5kg', 'Greek yogurt', 'Plain Greek yogurt, 2%',
     'mass', '5 kg tub', 5000, 27.00, 'sample', 6),
    ('everglades-dairy', 'eggs-180', 'Eggs', 'Large eggs',
     'count', 'Case of 15 dozen', 180, 48.00, 'sample', 6),
    -- Biscayne Kitchen Supply
    ('biscayne-kitchen', 'feta-6x1kg', 'Feta', 'Feta block, vacuum packed',
     'mass', 'Case of 6 x 1 kg', 6000, 69.00, 'sample', 2),
    ('biscayne-kitchen', 'olive-oil-3l', 'Olive oil', 'Extra virgin olive oil',
     'volume', '3 L tin', 3000, 31.50, 'sample', 2),
    ('biscayne-kitchen', 'eggs-180', 'Eggs', 'Large eggs',
     'count', 'Case of 15 dozen', 180, 50.50, 'sample', 2),
    ('biscayne-kitchen', 'chicken-thigh-5kg', 'Chicken thigh', 'Boneless chicken thigh, IQF',
     'mass', '5 kg case', 5000, 27.50, 'sample', 2),
    ('biscayne-kitchen', 'tomatoes-25lb', 'Tomatoes', 'Vine-ripe tomatoes, 6x6',
     'mass', '25 lb carton', 11339.8093, 50.00, 'usda', 2),
    -- 45 days old on purpose: shows the "stale" label
    ('biscayne-kitchen', 'rice-50lb', 'Rice', 'Long-grain white rice',
     'mass', '50 lb bag', 22679.6185, 32.00, 'sample', 45)
) AS p (vendor_slug, sku, ingredient_name, product_name, kind, pack_description,
        pack_size, price, source_type, days_ago)
JOIN marketplace_vendors v ON v.slug = p.vendor_slug
ON CONFLICT (marketplace_vendor_id, sku) DO UPDATE SET
    ingredient_name = EXCLUDED.ingredient_name,
    product_name = EXCLUDED.product_name,
    kind = EXCLUDED.kind,
    pack_description = EXCLUDED.pack_description,
    pack_size_base_unit = EXCLUDED.pack_size_base_unit,
    price_per_pack = EXCLUDED.price_per_pack,
    price_source = EXCLUDED.price_source,
    -- The price date moves only when the price or the pack changes, so "Updated <date>"
    -- is when the price really changed, not when the backend last started
    price_updated_at = CASE
        WHEN (marketplace_products.price_per_pack, marketplace_products.pack_size_base_unit)
             IS DISTINCT FROM (EXCLUDED.price_per_pack, EXCLUDED.pack_size_base_unit)
        THEN EXCLUDED.price_updated_at
        ELSE marketplace_products.price_updated_at
    END,
    updated_at = now()
-- Only rows whose values changed are written
WHERE (marketplace_products.ingredient_name, marketplace_products.product_name,
       marketplace_products.kind, marketplace_products.pack_description,
       marketplace_products.pack_size_base_unit, marketplace_products.price_per_pack,
       marketplace_products.price_source)
    IS DISTINCT FROM
      (EXCLUDED.ingredient_name, EXCLUDED.product_name, EXCLUDED.kind,
       EXCLUDED.pack_description, EXCLUDED.pack_size_base_unit, EXCLUDED.price_per_pack,
       EXCLUDED.price_source);

-- 3. Reference prices: REAL USDA AMS Market News prices, Miami Terminal Market, 2026-12-01.
-- Shown to restaurants in Florida. Low and high are USDA's price range for one pack.
INSERT INTO marketplace_reference_prices (
    slug, ingredient_name, description, kind, pack_description, pack_size_base_unit,
    price_low, price_high, market_name, region, country, source, reported_on
)
SELECT r.slug, r.ingredient_name, r.description, r.kind, r.pack_description, r.pack_size,
       r.price_low, r.price_high, 'Miami Terminal Market', 'FL', 'US',
       'USDA AMS Market News, report ' || r.report, DATE '2026-12-01'
FROM (
    VALUES
    ('usda-miami-tomatoes-vine-ripe-5x6', 'Tomatoes', 'Vine-ripe, 5x6 size, from Florida',
     'mass', '25 lb carton', 11339.8093, 40.00, 46.00, 'MH_FV020'),
    ('usda-miami-tomatoes-roma-large', 'Roma tomatoes', 'Roma, large, from Florida',
     'mass', '25 lb carton', 11339.8093, 35.00, 38.00, 'MH_FV020'),
    ('usda-miami-carrots-jumbo', 'Carrots', 'Jumbo, from Mexico',
     'mass', '50 lb sack', 22679.6185, 20.00, 24.00, 'MH_FV020'),
    ('usda-miami-spinach-flat-4lb', 'Spinach', 'Flat, from Arizona-California',
     'mass', '4 lb carton', 1814.3695, 14.00, 15.00, 'MH_FV020'),
    ('usda-miami-dill-1lb', 'Dill', 'From Peru',
     'mass', '1 lb bag', 453.5924, 5.00, 6.00, 'MH_FV020'),
    ('usda-miami-mint-1lb', 'Mint', 'From Mexico',
     'mass', '1 lb bag', 453.5924, 4.00, 5.00, 'MH_FV020'),
    ('usda-miami-oregano-1lb', 'Oregano', 'From Guatemala',
     'mass', '1 lb bag', 453.5924, 7.00, 7.50, 'MH_FV020'),
    ('usda-miami-romaine-24', 'Romaine lettuce', '24 heads, from Arizona-California',
     'count', 'Carton of 24 heads', 24, 30.00, 32.00, 'MH_FV020'),
    ('usda-miami-parsley-plain-60', 'Parsley', 'Plain, 60 bunches, from Arizona-California',
     'count', 'Carton of 60 bunches', 60, 33.00, 38.00, 'MH_FV020'),
    ('usda-miami-onions-red-jumbo', 'Red onions', 'Red, jumbo, from California',
     'mass', '25 lb sack', 11339.8093, 17.00, 19.00, 'MH_FV030'),
    ('usda-miami-potatoes-russet-70', 'Potatoes', 'Russet, 70 count, from Idaho',
     'mass', '50 lb carton', 22679.6185, 34.00, 38.00, 'MH_FV030'),
    ('usda-miami-lemons-140', 'Lemons', '140 count, from Chile',
     'mass', '17 kg carton', 17000, 27.00, 30.00, 'MH_FV010'),
    ('usda-miami-limes-175', 'Limes', 'Seedless, 175 count, from Mexico',
     'mass', '40 lb carton', 18143.6948, 42.00, 44.00, 'MH_FV010')
) AS r (slug, ingredient_name, description, kind, pack_description, pack_size,
        price_low, price_high, report)
ON CONFLICT (slug) DO UPDATE SET
    ingredient_name = EXCLUDED.ingredient_name,
    description = EXCLUDED.description,
    kind = EXCLUDED.kind,
    pack_description = EXCLUDED.pack_description,
    pack_size_base_unit = EXCLUDED.pack_size_base_unit,
    price_low = EXCLUDED.price_low,
    price_high = EXCLUDED.price_high,
    market_name = EXCLUDED.market_name,
    region = EXCLUDED.region,
    country = EXCLUDED.country,
    source = EXCLUDED.source,
    reported_on = EXCLUDED.reported_on,
    updated_at = now()
-- Only rows whose values changed are written
WHERE (marketplace_reference_prices.ingredient_name, marketplace_reference_prices.description,
       marketplace_reference_prices.kind, marketplace_reference_prices.pack_description,
       marketplace_reference_prices.pack_size_base_unit, marketplace_reference_prices.price_low,
       marketplace_reference_prices.price_high, marketplace_reference_prices.market_name,
       marketplace_reference_prices.region, marketplace_reference_prices.country,
       marketplace_reference_prices.source, marketplace_reference_prices.reported_on)
    IS DISTINCT FROM
      (EXCLUDED.ingredient_name, EXCLUDED.description, EXCLUDED.kind, EXCLUDED.pack_description,
       EXCLUDED.pack_size_base_unit, EXCLUDED.price_low, EXCLUDED.price_high,
       EXCLUDED.market_name, EXCLUDED.region, EXCLUDED.country, EXCLUDED.source,
       EXCLUDED.reported_on);
