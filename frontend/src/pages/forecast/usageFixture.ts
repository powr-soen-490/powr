// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// A small GET /api/usage reply for the Forecast page's tests. Sales were last imported on
// Wednesday Dec 9; the forecast runs Thursday Dec 10 to Wednesday Dec 23.

import type {
  DayForecast,
  DayUsage,
  IngredientUsage,
  RecipeCoverage,
  UsageOverview,
} from '../../api/usage'
import { addDays } from './usageData'

const HISTORY_END = '2026-12-09'

// The same amount on each of the `days` days up to Dec 9.
const used = (days: number, quantity: string): DayUsage[] =>
  Array.from({ length: days }, (_, i) => ({
    business_date: addDays(HISTORY_END, i + 1 - days),
    quantity,
  }))

// 14 forecast days from Dec 10; the given day's middle estimate is bigger.
const forecast = (p50: number, busyDay = 3, busy = p50 * 2): DayForecast[] =>
  Array.from({ length: 14 }, (_, i) => {
    const middle = i === busyDay ? busy : p50
    return {
      business_date: addDays(HISTORY_END, i + 1),
      p10: String(middle * 0.6),
      p50: String(middle),
      p90: String(middle * 1.4),
    }
  })

const ingredient = (
  fields: Partial<IngredientUsage> & Pick<IngredientUsage, 'id' | 'name'>,
): IngredientUsage => ({
  kind: 'mass',
  base_unit: 'g',
  history: [],
  forecast: [],
  dishes: [],
  ...fields,
})

export const OVERVIEW: UsageOverview = {
  history_start: addDays(HISTORY_END, -29),
  history_end: HISTORY_END,
  run: {
    id: 'run-1',
    finished_at: '2026-12-09T08:00:00Z',
    training_end: HISTORY_END,
    low_confidence: false,
  },
  coverage: null,
  ingredients: [
    // 7 days: 6 × 1 kg + 2 kg on Sunday = 8 kg, against 7 × 1 kg = 7 kg before (+14%).
    ingredient({
      id: 'feta',
      name: 'Feta',
      history: used(30, '1000'),
      forecast: forecast(1000),
      dishes: [
        { dish_name: 'Horiatiki salad', quantity: '24000' },
        { dish_name: 'Gyro plate', quantity: '6000' },
      ],
    }),
    // 7 days: 6 × 0.5 L + 1 L = 4 L, against 7 × 0.6 L = 4.2 L before (-5%).
    ingredient({
      id: 'oil',
      name: 'Olive oil',
      kind: 'volume',
      base_unit: 'ml',
      history: used(30, '600'),
      forecast: forecast(500),
    }),
    // 7 days: 6 × 20 + 40 = 160 each, against 7 × 23 = 161 each before (-1%).
    ingredient({
      id: 'pita',
      name: 'Pita',
      kind: 'count',
      base_unit: 'each',
      history: used(30, '23'),
      forecast: forecast(20),
    }),
    // Not used in the last 30 days: new.
    ingredient({ id: 'lamb', name: 'Lamb leg', forecast: forecast(300, 5) }),
  ],
}

// Recipes cover 72% of the 28 days' revenue; two dishes have none.
export const LOW_COVERAGE: RecipeCoverage = {
  start: '2026-11-12',
  end: HISTORY_END,
  plates: '1200',
  unmapped_plates: '300',
  revenue: '20000.00',
  unmapped_revenue: '5600.00',
  mapped_share: '0.7200',
  low_coverage: true,
  top_unmapped: [
    { name: 'Spanakopita', plates: '210', revenue: '4200.00' },
    { name: 'Baklava', plates: '90', revenue: '1400.00' },
  ],
}
