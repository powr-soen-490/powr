// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Mock supplier orders until the orders API exists; same suppliers and prices as the Vendors
// and Home mocks. Suggested quantities come from the 14-day forecast only (no stock counts).

export type Category = 'meat' | 'dairy' | 'produce'

export type Line = {
  ingredient: string
  category: Category
  why: string
  need: string
  pack: { name: string; size: number; unit: string }
  packPrice: number
  // Last week's pack price, when the supplier had one; the price change % compares to it.
  lastWeekPackPrice?: number
  suggested: number
  // What the manager typed, when it differs from the suggestion.
  edited?: number
}

export type Order = {
  id: string
  vendor: string
  delivery: string
  minimum: number
  leadDays: number
  approved: boolean
  lines: Line[]
}

const CASE_5KG = { name: 'case', size: 5, unit: 'kg' }
const BOX_10KG = { name: 'box', size: 10, unit: 'kg' }

export const INITIAL_ORDERS: Order[] = [
  {
    id: 'costco',
    vendor: 'Costco',
    delivery: 'Wed, Oct 14',
    minimum: 400,
    leadDays: 2,
    approved: false,
    lines: [
      {
        ingredient: 'Chicken thigh, boneless',
        category: 'meat',
        why: 'Busy weekend ahead',
        need: '40 kg',
        pack: CASE_5KG,
        packPrice: 27,
        lastWeekPackPrice: 26,
        suggested: 7,
      },
      {
        ingredient: 'Lamb leg',
        category: 'meat',
        why: 'Gyro sales up 4%',
        need: '12 kg',
        pack: CASE_5KG,
        packPrice: 55,
        lastWeekPackPrice: 58,
        suggested: 2,
        edited: 3,
      },
      {
        ingredient: 'Ground beef',
        category: 'meat',
        why: 'Steady demand',
        need: '15 kg',
        pack: CASE_5KG,
        packPrice: 40,
        suggested: 2,
      },
    ],
  },
  {
    id: 'iga',
    vendor: 'IGA',
    delivery: 'Thu, Oct 15',
    minimum: 350,
    leadDays: 1,
    approved: false,
    lines: [
      {
        ingredient: 'Feta, block',
        category: 'dairy',
        why: 'Horiatiki on every table',
        need: '18 kg',
        pack: { name: 'case', size: 4, unit: 'kg' },
        packPrice: 48,
        lastWeekPackPrice: 48,
        suggested: 4,
      },
      {
        ingredient: 'Greek yogurt',
        category: 'dairy',
        why: 'Tzatziki for souvlaki',
        need: '22 kg',
        pack: { name: 'tub', size: 5, unit: 'kg' },
        packPrice: 30,
        lastWeekPackPrice: 28,
        suggested: 4,
      },
    ],
  },
  {
    id: 'maxi',
    vendor: 'Maxi',
    delivery: 'Thu, Oct 15',
    minimum: 0,
    leadDays: 1,
    approved: true,
    lines: [
      {
        ingredient: 'Tomatoes',
        category: 'produce',
        why: 'Busy weekend ahead',
        need: '30 kg',
        pack: BOX_10KG,
        packPrice: 25,
        lastWeekPackPrice: 27,
        suggested: 3,
      },
      {
        ingredient: 'Cucumbers',
        category: 'produce',
        why: 'Steady demand',
        need: '12 kg',
        pack: BOX_10KG,
        packPrice: 18,
        lastWeekPackPrice: 17.5,
        suggested: 1,
      },
    ],
  },
]

export const qty = (line: Line) => line.edited ?? line.suggested
export const lineTotal = (line: Line) => qty(line) * line.packPrice
export const orderTotal = (order: Order) =>
  order.lines.reduce((sum, line) => sum + lineTotal(line), 0)
// How much is missing to reach the supplier's minimum; 0 once approved or when there is none.
export const shortBy = (order: Order) =>
  order.approved ? 0 : Math.max(0, order.minimum - orderTotal(order))

export function plural(n: number, word: string) {
  if (n === 1) return `${n} ${word}`
  return `${n} ${word}${word.endsWith('x') ? 'es' : 's'}`
}

export const money = (n: number) => `$${n.toLocaleString('en-US', { maximumFractionDigits: 2 })}`

// "1 case = 5 kg · $5.40/kg"
export function packText(line: Line) {
  const perUnit = (line.packPrice / line.pack.size).toFixed(2)
  return `1 ${line.pack.name} = ${line.pack.size} ${line.pack.unit} · $${perUnit}/${line.pack.unit}`
}

// Pack price change since last week in percent, one decimal; null without last week's price.
export function priceChange(line: Line): number | null {
  if (!line.lastWeekPackPrice) return null
  return (
    Math.round(((line.packPrice - line.lastWeekPackPrice) / line.lastWeekPackPrice) * 1000) / 10
  )
}

export type OrderStatus = 'approved' | 'below-minimum' | 'to-approve'

export function orderStatus(order: Order): OrderStatus {
  if (order.approved) return 'approved'
  return shortBy(order) > 0 ? 'below-minimum' : 'to-approve'
}

export const STATUS_LABELS: Record<OrderStatus, string> = {
  approved: 'Approved',
  'below-minimum': 'Below minimum',
  'to-approve': 'To approve',
}
