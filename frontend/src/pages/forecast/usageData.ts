// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// The Forecast page's numbers, worked out from GET /api/usage (issue #184). The backend sends
// grams, millilitres and counts as decimal strings; the page shows kg, L and each. Only usage:
// powr doesn't track stock, so nothing here says what is on the shelf.

import type { BaseUnit, DayForecast, IngredientUsage } from '../../api/usage'

export const PERIODS = [7, 14] as const
export type Period = (typeof PERIODS)[number]

export type DisplayUnit = 'kg' | 'L' | 'each'
const DISPLAY: Record<BaseUnit, { unit: DisplayUnit; per: number }> = {
  g: { unit: 'kg', per: 1000 },
  ml: { unit: 'L', per: 1000 },
  each: { unit: 'each', per: 1 },
}

export const displayUnit = (ingredient: IngredientUsage) => DISPLAY[ingredient.base_unit].unit

// A quantity from the backend, in the unit the page shows (800 g -> 0.8 kg).
export const toDisplay = (quantity: string, ingredient: IngredientUsage) =>
  Number(quantity) / DISPLAY[ingredient.base_unit].per

// "12.5 kg", "0.04 kg", "81 each": one decimal, two for small amounts, whole counts.
export function formatAmount(amount: number, unit: DisplayUnit): string {
  if (unit === 'each') return `${Math.round(amount).toLocaleString('en-US')} each`
  const digits = amount > 0 && amount < 0.1 ? 2 : 1
  const shown = Number(amount.toFixed(digits)).toLocaleString('en-US', {
    maximumFractionDigits: digits,
  })
  return `${shown} ${unit}`
}

// Dates come as "2026-12-10"; read them as local calendar days so no time zone moves them.
export function parseDay(day: string): Date {
  const [year, month, date] = day.split('-').map(Number)
  return new Date(year, month - 1, date)
}

export function addDays(day: string, days: number): string {
  const date = parseDay(day)
  date.setDate(date.getDate() + days)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

const WEEKDAY = new Intl.DateTimeFormat('en-US', { weekday: 'long' })
const LONG = new Intl.DateTimeFormat('en-US', { weekday: 'long', month: 'short', day: 'numeric' })

export const weekday = (day: string) => WEEKDAY.format(parseDay(day))

// "Thursday, Dec 10 – Wednesday, Dec 16": the forecast days, starting the day after training.
export function periodLabel(trainingEnd: string, period: Period): string {
  return `${LONG.format(parseDay(addDays(trainingEnd, 1)))} – ${LONG.format(parseDay(addDays(trainingEnd, period)))}`
}

export type DayPoint = { date: string; value: number; low: number; high: number; busy: boolean }

// The forecast for each day of the period, in display units. Days with no forecast row (no
// dish using the ingredient was forecast to sell) count as zero.
export function dailyForecast(
  ingredient: IngredientUsage,
  trainingEnd: string,
  period: Period,
): DayPoint[] {
  const byDate = new Map<string, DayForecast>(
    ingredient.forecast.map((day) => [day.business_date, day]),
  )
  const days = Array.from({ length: period }, (_, i) => {
    const date = addDays(trainingEnd, i + 1)
    const day = byDate.get(date)
    const amount = (value: string | undefined) =>
      value === undefined ? 0 : toDisplay(value, ingredient)
    return {
      date,
      value: amount(day?.p50),
      low: amount(day?.p10),
      high: amount(day?.p90),
      busy: false,
    }
  })
  const busiest = Math.max(...days.map((day) => day.value))
  return days.map((day) => ({ ...day, busy: busiest > 0 && day.value === busiest }))
}

const sum = (values: number[]) => values.reduce((total, n) => total + n, 0)

// What it used over the same number of days up to the last imported day.
export function lastPeriod(
  ingredient: IngredientUsage,
  historyEnd: string,
  period: Period,
): number {
  const from = addDays(historyEnd, 1 - period)
  return sum(
    ingredient.history
      .filter((day) => day.business_date >= from && day.business_date <= historyEnd)
      .map((day) => toDisplay(day.quantity, ingredient)),
  )
}

// Change against the last period, in whole percent; null when nothing was used then.
export function percentChange(forecast: number, last: number): number | null {
  if (last === 0) return forecast === 0 ? 0 : null
  return Math.round(((forecast - last) / last) * 100)
}

export type Trend = 'up' | 'down' | 'steady'

// Up or down when the change is big enough to matter for an order; small moves are steady.
export function trend(change: number | null): Trend {
  if (change === null || change >= 5) return 'up'
  if (change <= -2) return 'down'
  return 'steady'
}

export const TREND_LABELS: Record<Trend, string> = {
  up: 'Going up',
  down: 'Going down',
  steady: 'Steady',
}

export function busiestDay(days: DayPoint[]): string {
  const busiest = days.find((day) => day.busy)
  return busiest ? weekday(busiest.date) : '–'
}

export const periodName = (period: Period) =>
  period === 7 ? 'this week' : `over the next ${period} days`

// Green when more is used than before, red when less.
export function changeTone(change: number | null): string {
  if (change === null || change > 0) return 'up'
  return change < 0 ? 'down' : ''
}

export const HISTORY_DAYS = 30

export type UsedDay = { date: string; value: number }

// What was used each of the 30 days up to the last imported day, in display units. Days
// without a usage row (nothing with a recipe was sold) count as zero.
export function dailyHistory(ingredient: IngredientUsage, historyEnd: string): UsedDay[] {
  const byDate = new Map(ingredient.history.map((day) => [day.business_date, day.quantity]))
  return Array.from({ length: HISTORY_DAYS }, (_, i) => {
    const date = addDays(historyEnd, i + 1 - HISTORY_DAYS)
    const quantity = byDate.get(date)
    return { date, value: quantity === undefined ? 0 : toDisplay(quantity, ingredient) }
  })
}

// One ingredient's numbers for the chosen period, worked out once for the cards and the table.
export type Summary = {
  ingredient: IngredientUsage
  unit: DisplayUnit
  days: DayPoint[]
  history: UsedDay[]
  needed: number
  last: number
  change: number | null
  trend: Trend
}

export function summarize(
  ingredient: IngredientUsage,
  { trainingEnd, historyEnd }: { trainingEnd: string; historyEnd: string | null },
  period: Period,
): Summary {
  const days = dailyForecast(ingredient, trainingEnd, period)
  const needed = sum(days.map((day) => day.value))
  const last = historyEnd === null ? 0 : lastPeriod(ingredient, historyEnd, period)
  const change = percentChange(needed, last)
  const history = historyEnd === null ? [] : dailyHistory(ingredient, historyEnd)
  return {
    ingredient,
    unit: displayUnit(ingredient),
    days,
    history,
    needed,
    last,
    change,
    trend: trend(change),
  }
}
