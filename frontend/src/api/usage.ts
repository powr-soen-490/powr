// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Ingredient usage (issue #184): what each ingredient was used for lately and the 14-day
// forecast of what it will need. Quantities are decimal strings in the ingredient's base unit
// (g, ml or each), exactly as the backend sends them.

import { readDetail, send, SERVER_ERROR } from './client'

export type BaseUnit = 'g' | 'ml' | 'each'

export interface DayUsage {
  business_date: string
  quantity: string
}

export interface DayForecast {
  business_date: string
  p10: string
  p50: string
  p90: string
}

export interface DishUsage {
  dish_name: string
  quantity: string
}

export interface IngredientUsage {
  id: string
  name: string
  kind: 'mass' | 'volume' | 'count'
  base_unit: BaseUnit
  history: DayUsage[] // days with usage only
  forecast: DayForecast[]
  dishes: DishUsage[] // over the history days, most first
}

export interface UnmappedDish {
  name: string
  plates: string
  revenue: string
}

export interface RecipeCoverage {
  start: string
  end: string
  plates: string
  unmapped_plates: string
  revenue: string
  unmapped_revenue: string
  mapped_share: string // 0 to 1
  low_coverage: boolean // recipes cover under 80% of sales: amounts may be low
  top_unmapped: UnmappedDish[]
}

export interface ForecastRun {
  id: string
  finished_at: string
  training_end: string
  low_confidence: boolean // the run did not beat "same as last week" in its backtest
}

export interface UsageOverview {
  history_start: string | null
  history_end: string | null // the last imported day
  run: ForecastRun | null
  coverage: RecipeCoverage | null
  ingredients: IngredientUsage[] // most needed first
}

export class UsageApiError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'UsageApiError'
  }
}

async function request<T>(method: string, path: string): Promise<T> {
  const response = await send(method, path, undefined, (message) => new UsageApiError(message))
  if (!response.ok) {
    const detail = await readDetail(response)
    throw new UsageApiError(response.status >= 500 || !detail ? SERVER_ERROR : detail)
  }
  return (await response.json()) as T
}

export function getUsageOverview(): Promise<UsageOverview> {
  return request('GET', '/api/usage')
}

// Owners only: works the restaurant's whole ingredient usage out again.
export function recalculateUsage(): Promise<{ rows: number }> {
  return request('POST', '/api/usage/recompute')
}
