// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Display and sorting helpers for the vendor marketplace (issue #186).

import type { MarketplaceProduct, PriceComparison, UnitKind } from '../../api/marketplace'
import type { Ingredient } from '../../api/recipes'

const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

// TODO(#186 follow-up): every marketplace price is in US dollars today, because the only seeded
// vendors are in South Florida. Addresses (and marketplace_vendors.country) already allow
// Canada, so before a Canadian vendor is added, pick the currency from the vendor's country
// (CAD for CA) instead of this fixed USD format.
const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })

export function formatMoney(amount: string | number): string {
  return money.format(Number(amount))
}

export function formatWeekdays(days: number[]): string {
  return [...days]
    .sort((a, b) => a - b)
    .map((d) => WEEKDAYS[d] ?? '?')
    .join(', ')
}

export function formatMinimum(amount: string | null): string {
  return amount === null ? 'No minimum listed' : `${formatMoney(amount)} minimum`
}

// timeZone 'UTC' shows a plain date (e.g. a USDA report date, sent as midnight UTC) as that
// same date; in the local time zone it would read as the evening before in the Americas.
export function formatDate(iso: string, timeZone?: string): string {
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    timeZone,
  })
}

// "$12.50 / kg", or "$3.53–$4.06 / kg" for a reference price range
export function formatUnitPrice(row: PriceComparison): string {
  const low = formatMoney(row.price_per_unit)
  const price =
    row.price_per_unit_high && row.price_per_unit_high !== row.price_per_unit
      ? `${low}–${formatMoney(row.price_per_unit_high)}`
      : low
  return `${price} / ${row.unit}`
}

const PER_UNIT: Record<UnitKind, { unit: string; baseUnits: number }> = {
  mass: { unit: 'kg', baseUnits: 1000 }, // packs are in g
  volume: { unit: 'L', baseUnits: 1000 }, // packs are in ml
  count: { unit: 'each', baseUnits: 1 },
}

// "$13.90 / kg" for a $27.80 pack of 2000 g: lets packs of different sizes be compared
export function formatPerUnit(
  pricePerPack: string,
  packSizeBaseUnit: string,
  kind: UnitKind,
): string {
  const { unit, baseUnits } = PER_UNIT[kind]
  return `${formatMoney((Number(pricePerPack) / Number(packSizeBaseUnit)) * baseUnits)} / ${unit}`
}

export function formatPackPrice(row: PriceComparison): string {
  const low = formatMoney(row.price_per_pack)
  return row.price_per_pack_high && row.price_per_pack_high !== row.price_per_pack
    ? `${low}–${formatMoney(row.price_per_pack_high)}`
    : low
}

export type ComparisonSort = 'price-asc' | 'price-desc' | 'vendor' | 'minimum' | 'updated'

export const COMPARISON_SORTS: { value: ComparisonSort; label: string }[] = [
  { value: 'price-asc', label: 'Price per unit: low to high' },
  { value: 'price-desc', label: 'Price per unit: high to low' },
  { value: 'vendor', label: 'Vendor name' },
  { value: 'minimum', label: 'Minimum order: low to high' },
  { value: 'updated', label: 'Last updated: newest first' },
]

function vendorName(row: PriceComparison): string {
  return row.vendor?.name ?? row.market_name ?? ''
}

function minimumOf(row: PriceComparison): number {
  const amount = row.vendor?.order_minimum_amount
  return amount == null ? Number.MAX_SAFE_INTEGER : Number(amount)
}

// Rows of different units (kg vs each) can't be compared by price, so price sorts keep each
// unit together. Reference prices have no minimum, so they go last on that sort.
const COMPARE: Record<ComparisonSort, (a: PriceComparison, b: PriceComparison) => number> = {
  'price-asc': (a, b) =>
    a.unit.localeCompare(b.unit) || Number(a.price_per_unit) - Number(b.price_per_unit),
  'price-desc': (a, b) =>
    a.unit.localeCompare(b.unit) || Number(b.price_per_unit) - Number(a.price_per_unit),
  vendor: (a, b) => vendorName(a).localeCompare(vendorName(b)),
  minimum: (a, b) => minimumOf(a) - minimumOf(b),
  updated: (a, b) => Date.parse(b.price_updated_at) - Date.parse(a.price_updated_at),
}

export function sortComparisons(rows: PriceComparison[], sort: ComparisonSort): PriceComparison[] {
  return [...rows].sort(COMPARE[sort])
}

// The id of the cheapest quote (not reference) per kg, L or each, for each unit shown.
export function cheapestQuoteIds(rows: PriceComparison[]): Set<string> {
  const best = new Map<string, PriceComparison>()
  for (const row of rows) {
    if (row.type !== 'quote') continue
    const current = best.get(row.unit)
    if (!current || Number(row.price_per_unit) < Number(current.price_per_unit))
      best.set(row.unit, row)
  }
  return new Set([...best.values()].map((row) => row.id))
}

// The restaurant's ingredient with the same name (any capitals) that is measured the same way
// (weight, volume or count), if any. "Add to my vendors" chooses it for the product.
export function matchingIngredient(
  product: MarketplaceProduct,
  ingredients: Ingredient[],
): Ingredient | undefined {
  const name = product.ingredient_name.trim().toLowerCase()
  return ingredients.find((i) => i.kind === product.kind && i.name.trim().toLowerCase() === name)
}
