# Vendor marketplace

The **Marketplace** tab of the Vendors page (U-S #9, issue #186) lets the kitchen manager browse
vendors that deliver to the restaurant, compare their prices per kg, L or each, and copy a
vendor and some of its products into the restaurant's own vendors. Where the data comes from
was decided in spike #185 ([wiki: Vendor Marketplace: Data and
Partners](https://github.com/powr-soen-490/powr/wiki/Vendor-Marketplace:-Data-and-Partners)).

This page explains where the data comes from, the rules the code follows, and how to update
the catalog. Read it before changing anything in `app/modules/marketplace/`,
`app/modules/vendors/copy_*.py` or `backend/db/1[0-2]_*.sql`.

## Table of contents

1. [Where the data comes from](#where-the-data-comes-from)
2. [How it is stored](#how-it-is-stored)
3. [Rules](#rules)
4. [Updating the catalog](#updating-the-catalog)
5. [Refreshing the USDA reference prices](#refreshing-the-usda-reference-prices)
6. [Endpoints](#endpoints)
7. [Demo](#demo)
8. [Known limits and follow-ups](#known-limits-and-follow-ups)

## Where the data comes from

No distributor or ordering platform gives us a live catalog (see the spike), so the
marketplace is a **catalog we curate and ship with the app**, in
`backend/db/12_marketplace_seed.sql`.

| Data | Real? | Source | Label shown to users |
|---|---|---|---|
| Vendors (6, all in South Florida) | **No, made up** | Written by the team. Phones use the fictional 555-01xx range, emails end in `.example` | — |
| Produce prices (tomatoes, onions, lemons, herbs…) | Realistic | Real USDA Miami price for the same pack, plus a 25–35% distributor markup | `Sample data, based on USDA Miami terminal prices of 2026-12-01` |
| Other prices (feta, lamb, olive oil, pita…) | Realistic estimates | Written by the team | `Sample data` |
| Reference prices (13) | **Yes** | USDA AMS Market News, Miami Terminal Market, 2026-12-01: reports MH_FV010 (fruit), MH_FV020 (vegetables), MH_FV030 (onions and potatoes) | `Reference price`, with the report name |

Why made-up vendors: showing a real business with a price it never quoted would mislead
whoever watches the demo and could misrepresent that business. No real company is named.

Why not Google Places: its terms only allow storing **place IDs** permanently (coordinates for
up to 30 days), not names, phones or addresses, so it cannot fill a seed file. It stays a
possible future discovery tool.

## How it is stored

```
marketplace_vendors           shared catalog, no restaurant_id, read-only for users
  └─ marketplace_products     what each vendor sells: pack, size in g/ml/each, price, source, date
marketplace_reference_prices  USDA benchmarks: a low-high range per pack, market, report, date

vendors.marketplace_vendor_id          the restaurant's copy -> the catalog vendor it came from
vendor_items.marketplace_product_id    the copied item -> the catalog product it came from
vendor_items.marketplace_price_seen    the catalog price when last copied or reviewed
vendor_items.marketplace_pack_seen     the catalog pack size (g, ml or each) seen at that moment
```

The catalog tables are the only tables without a `restaurant_id`: every restaurant reads the
same catalog. Everything a restaurant owns (its copies) stays in `vendors` and `vendor_items`,
filtered by `restaurant_id` like every other table. If a catalog row is deleted, the links
become `NULL` and the restaurant's copy keeps working.

Code:

| Where | What |
|---|---|
| `app/modules/restaurants/` | The restaurant's address (`GET /api/restaurant`, `PUT /api/restaurant/address`), postal code rules, the list of countries and regions. The module also creates, updates and archives restaurants and manages their members |
| `app/modules/marketplace/service.py` | Area matching, price per unit, stale prices, the comparison |
| `app/modules/marketplace/add_service.py` | Checks an "Add to my vendors" request |
| `app/modules/marketplace/price_service.py` | Which copied items changed price; Update and Dismiss |
| `app/modules/vendors/copy_service.py` | Saves the copy and the price reviews, in one transaction each |
| `frontend/src/pages/marketplace/` | The Marketplace tab, the comparison table, the Add dialog |
| `frontend/src/pages/inventory/ApiVendorDialog.tsx`, `PriceChangesDialog.tsx` | Filling in a copied vendor's details; reviewing price changes |

The marketplace module reads the restaurant's address and its vendors only through the
restaurants and vendors **services**, never their repositories (architecture rule).

## Rules

**Delivery area.** A restaurant's address has a country (US or CA) and a postal code in a
standard form: US ZIP codes keep 5 digits (`33431-1234` → `33431`, leading zeros kept, stored as
text), Canadian codes are upper case with one space (`h3a0g4` → `H3A 0G4`). A catalog vendor
lists the postal code **prefixes** it delivers to (`334` = the Palm Beach area). It is shown when
the restaurant's postal code starts with one of them, in the same country. US prefixes have 3
digits; Canadian ones 1 to 3 characters. Reference prices are shown to restaurants in the same
state or province (`region`).

**Prices.** Every price is compared per kg (mass), L (volume) or each (count), worked out from
the pack size stored in g, ml or each. The exact value is used for sorting; it is rounded to the
cent only for display. A price older than **30 days** is stale. A reference price is a range,
never a quote: it has no vendor and can never be added.

**Add to my vendors.**

- A restaurant has at most one copy of each catalog vendor (unique index
  `uq_vendors_marketplace_vendor`). Adding the same vendor again adds the new products to the
  existing copy; products already copied are skipped, so pressing Add twice changes nothing.
- Each chosen product names one of the restaurant's ingredients, and both must be measured the
  same way (mass, volume or count). The Add dialog picks an ingredient with the same name for
  you, or creates one.
- Copied: name, phone, email, delivery days, order minimum, and each product's pack and price.
  **Never copied: the order cutoff**, which is agreed between the vendor and each restaurant.
- A copied item becomes the ingredient's preferred vendor only if it has none yet.
- A copied vendor **needs details** while its order minimum or cutoff is empty. The My vendors
  tab shows a badge until they are filled in. Blocking such a vendor from orders is left to the
  order engine (U-S #10).

**Price changes.** When an item is copied, the catalog price and pack size are kept as
`marketplace_price_seen` and `marketplace_pack_seen`. The item "changed" when the catalog price
**or pack** now differs from the ones seen (a smaller pack at the same price costs more per kg),
**not** from the restaurant's own, so a price Marco negotiated is never reported again and
again. The review window shows each price per kg, L or each, since the packs can differ.
**Update** copies the catalog pack and price into the item; **Keep my price** (Dismiss) leaves
the item alone. Both set the price and pack seen to the current catalog ones. Update is refused
when the product is now sold another way (e.g. by count) than the ingredient is measured; only
Keep my price works then. No price history is kept.

## Updating the catalog

`12_marketplace_seed.sql` runs on every backend start, like every script in `backend/db/`.

- **To change a value**, edit it and restart the backend. Rows are matched by `slug`
  (vendors, reference prices) or by vendor + `sku` (products) and updated in place, so never
  rename a slug or sku you want to keep.
- **To add a vendor or product**, add a row with a new slug or sku.
- **Removing a row from the file does not delete it** from databases that already have it.
  Delete it with SQL as well.
- **Dates.** A sample product's price is dated `days_ago` days before the script first adds it,
  or before the run that changes its price or pack. Restarts that change nothing write nothing,
  so "Updated <date>" is when the price really changed. Biscayne's rice is 45 days old on
  purpose, to show the stale label. On a long-lived database (staging) the other sample prices
  go stale after 30 days without a change, like a real catalog; changing a price in the seed
  refreshes its date. Reference prices keep their real USDA report date, so they go stale too;
  refresh them (next section).
- **Every environment.** The seed runs everywhere on purpose: until real vendors join (spike
  #185), this curated catalog is the marketplace, and the demo runs on staging. Every sample row
  says "Sample data". Gate or remove the sample vendors before a production launch with real
  vendors.
- **Weights.** 1 lb = 453.5924 g, so 25 lb = 11339.8093 g and 50 lb = 22679.6185 g.
- Changing a product's price makes every restaurant that copied it see "price changed". That is
  also how to demo that feature.
- `tests/integration/test_marketplace_catalog.py` checks the seed: Florida-only sample data, the
  three feta vendors for Boca Raton, exactly one stale product, the USDA numbers. Update it when
  the catalog changes on purpose.

## Refreshing the USDA reference prices

The reports are public and need no account on the website:

1. Open <https://mymarketnews.ams.usda.gov/public_data?slug_id=2311> (vegetables). Fruit is
   `slug_id=2310`, onions and potatoes `2312`.
2. In **Report Section**, choose **Report Details**, then **GET DATA**.
3. For each row of the seed's reference prices, find the same commodity, variety, size and
   package, and copy its **low price** and **high price**.
4. Use only packages with a stated weight or count (`25 lb cartons`, `17 kg cartons`,
   `cartons 24s`). Bushel cartons have no stated weight, which is why cucumbers have no
   reference price.
5. Update the report date (`DATE '2026-12-01'` in the seed) and the date in the comments and in
   the produce `price_source` text, then run the catalog tests.

The MyMarketNews API (`https://marsapi.ams.usda.gov`) has the same data but needs a free API key;
powr does not call it.

## Endpoints

The marketplace endpoints need a signed-in user and sit behind the `page_inventory` flag, like
the Vendors page. The restaurant endpoints are not behind a flag, and the countries list needs no
sign-in.

| Endpoint | What it does |
|---|---|
| `GET /api/restaurant`, `PUT /api/restaurant/address`, `GET /api/restaurant/countries` | Read and save the address (saving is owner only); the countries and their regions |
| `GET /api/marketplace/vendors` | Catalog vendors near the restaurant, with their products and `my_vendor_id` |
| `GET /api/marketplace/products?q=feta` | Quotes and reference prices whose name contains `q`, cheapest per unit first |
| `GET /api/marketplace/vendors/{id}/my-ingredients` | The restaurant's active ingredients named like one of the vendor's products, so the Add dialog loads in two requests |
| `POST /api/marketplace/vendors/{id}/add` | Copies the vendor and the chosen `{marketplace_product_id, ingredient_id}` pairs. Leaving out `ingredient_id` adds a new ingredient named like the product (or reuses one with that name, never an archived one), in the same transaction, so a failed add leaves nothing behind |
| `GET /api/marketplace/price-changes?vendor_id=` | Copied items whose catalog price changed |
| `POST /api/marketplace/price-changes/update` / `dismiss` | Update, or keep the restaurant's price, for a list of item ids |

Without an address, the marketplace endpoints answer `409` with a message asking for one.

## Demo

The issue's demo steps, on a fresh database:

1. Settings → Account Settings → **Restaurant details**: enter an address in Boca Raton, FL 33431.
2. Vendors → **Marketplace**: five vendors deliver there (Everglades Dairy & Eggs delivers to
   Broward and Miami-Dade only, so it is not shown).
3. Search **feta**: Biscayne Kitchen Supply $11.50/kg, Palm Beach Fresh & Dairy $12.50/kg,
   Aegean Imports Wholesale $13.90/kg. Search **tomato** to see the USDA reference rows and
   **rice** to see a stale price.
4. **Add** Biscayne's feta, choose the Feta ingredient (or create it), then open **My vendors**:
   Biscayne shows the Marketplace and Needs details badges. Edit it and add a cutoff time.
5. Price changes: change `feta-6x1kg`'s price in the seed, restart the backend, and Biscayne's
   card shows "1 price changed in the marketplace · Review".

## Known limits and follow-ups

- Address autocomplete (e.g. Google Places Autocomplete) needs an API key and a billing
  account; the address is typed by hand for now.
- Reference prices are copied by hand; a scheduled USDA sync would need the API key.
- Only South Florida vendors are seeded. Canadian addresses work, but no Canadian vendor exists
  yet, and USDA prices are US-only.
- A postal prefix is approximate: a vendor may not reach every street of its area.
- Prices are shown in US dollars. Pick the currency from the vendor's country before adding a
  Canadian vendor.
- The Vendors page's item table is still mock data (#67 follow-up).
