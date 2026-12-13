// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { describe, expect, it } from 'vitest'
import type { PriceComparison } from '../../api/marketplace'
import {
  cheapestQuoteIds,
  formatDate,
  formatMinimum,
  formatUnitPrice,
  formatWeekdays,
  sortComparisons,
} from './format'

function row(id: string, perUnit: string, changes: Partial<PriceComparison> = {}): PriceComparison {
  return {
    type: 'quote',
    id,
    ingredient_name: 'Feta',
    product_name: 'Feta',
    kind: 'mass',
    unit: 'kg',
    pack_description: '2 kg tub',
    pack_size_base_unit: '2000',
    price_per_pack: '27.80',
    price_per_pack_high: null,
    price_per_unit: perUnit,
    price_per_unit_high: null,
    source: 'Sample data',
    price_updated_at: '2026-11-28T12:00:00Z',
    is_stale: false,
    vendor: {
      id: `v-${id}`,
      name: `Vendor ${id}`,
      city: 'Miami',
      delivery_weekdays: [0],
      order_minimum_amount: '100.00',
      my_vendor_id: null,
    },
    market_name: null,
    ...changes,
  }
}

const usda = row('usda', '10.00', {
  type: 'reference',
  vendor: null,
  market_name: 'Miami Terminal Market',
  price_per_unit_high: '12.00',
  price_updated_at: '2026-10-01T00:00:00Z',
})

describe('marketplace formatting', () => {
  it('writes prices per unit, and ranges for reference prices', () => {
    expect(formatUnitPrice(row('a', '11.5'))).toBe('$11.50 / kg')
    expect(formatUnitPrice(usda)).toBe('$10.00–$12.00 / kg')
  })

  it('writes delivery days in week order', () => {
    expect(formatWeekdays([4, 0, 2])).toBe('Mon, Wed, Fri')
  })

  it('keeps a report date on its own day in every time zone', () => {
    // A USDA report date arrives as midnight UTC; in Florida that is the evening before
    expect(formatDate('2026-12-01T00:00:00Z', 'UTC')).toBe('Dec 1, 2026')
  })

  it('says when a vendor lists no minimum', () => {
    expect(formatMinimum(null)).toBe('No minimum listed')
    expect(formatMinimum('250.00')).toBe('$250.00 minimum')
  })
})

describe('sorting the comparison', () => {
  const b = row('b', '13.90', {
    vendor: { ...row('b', '0').vendor!, name: 'Aegean', order_minimum_amount: '250.00' },
  })
  const a = row('a', '11.50', {
    vendor: { ...row('a', '0').vendor!, name: 'Biscayne', order_minimum_amount: '400.00' },
    price_updated_at: '2026-11-30T00:00:00Z',
  })
  const eggs = row('e', '0.28', { unit: 'each' })
  const ids = (rows: PriceComparison[]) => rows.map((r) => r.id)

  it('sorts by price per unit both ways, keeping units apart', () => {
    expect(ids(sortComparisons([b, eggs, usda, a], 'price-asc'))).toEqual(['e', 'usda', 'a', 'b'])
    expect(ids(sortComparisons([b, eggs, usda, a], 'price-desc'))).toEqual(['e', 'b', 'a', 'usda'])
  })

  it('sorts by vendor, minimum order and last update', () => {
    expect(ids(sortComparisons([a, usda, b], 'vendor'))).toEqual(['b', 'a', 'usda'])
    // Reference prices have no minimum, so they go last
    expect(ids(sortComparisons([usda, a, b, usda], 'minimum'))).toEqual(['b', 'a', 'usda', 'usda'])
    expect(ids(sortComparisons([b, usda, a], 'updated'))).toEqual(['a', 'b', 'usda'])
  })

  it('marks the cheapest quote per unit, never a reference price', () => {
    expect(cheapestQuoteIds([b, a, usda, eggs])).toEqual(new Set(['a', 'e']))
  })
})
