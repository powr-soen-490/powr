// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Sample data for Home's ingredient forecast card, until it reads GET /api/usage like the
// Forecast page (pages/forecast/usageData.ts). Names and suppliers match the Orders mock.

export type Category = 'meat' | 'dairy' | 'produce' | 'pantry'

export type Ingredient = {
  id: string
  name: string
  category: Category
  unit: 'kg' | 'each'
  // Forecast use per day for the next 7 days, Monday first.
  week: number[]
  lastWeek: number
  supplier: string
  insight?: string
}

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
// How a usual week spreads over its days; for ingredients without their own daily numbers.
const SHAPE = [0.12, 0.12, 0.13, 0.13, 0.15, 0.19, 0.16]
function spread(total: number): number[] {
  const days = SHAPE.map((share) => Math.round(total * share * 10) / 10)
  // Put the rounding leftover on Saturday so the week still adds up to the total.
  const leftover = total - days.reduce((sum, n) => sum + n, 0)
  days[5] = Math.round((days[5] + leftover) * 10) / 10
  return days
}

export const INGREDIENTS: Ingredient[] = [
  {
    id: 'eggs',
    name: 'Eggs',
    category: 'dairy',
    unit: 'each',
    week: [9, 9, 10, 11, 13, 16, 13],
    lastWeek: 72,
    supplier: 'Costco',
    insight: "Brunch on Saturday and Sunday uses over a third of the week's eggs.",
  },
  {
    id: 'chicken',
    name: 'Chicken thigh, boneless',
    category: 'meat',
    unit: 'kg',
    week: [5, 5, 5, 6, 6, 7, 6],
    lastWeek: 36,
    supplier: 'Costco',
    insight: 'Souvlaki plates peak on Saturday night.',
  },
  {
    id: 'lamb',
    name: 'Lamb leg',
    category: 'meat',
    unit: 'kg',
    week: [1.5, 1.5, 1.5, 1.5, 2, 2.5, 1.5],
    lastWeek: 11.5,
    supplier: 'Costco',
    insight: 'Gyro sales are up 4%, mostly on Friday and Saturday.',
  },
  {
    id: 'feta',
    name: 'Feta, block',
    category: 'dairy',
    unit: 'kg',
    week: [2, 2, 2.5, 2.5, 3, 3.5, 2.5],
    lastWeek: 18.5,
    supplier: 'IGA',
    insight: 'Horiatiki salad sales dipped 3%, so feta use is slightly down.',
  },
  {
    id: 'tomatoes',
    name: 'Tomatoes',
    category: 'produce',
    unit: 'kg',
    week: [3.5, 3.5, 4, 4, 4.5, 6, 4.5],
    lastWeek: 29,
    supplier: 'Maxi',
    insight: "Saturday uses a fifth of the week's tomatoes.",
  },
  {
    id: 'yogurt',
    name: 'Greek yogurt',
    category: 'dairy',
    unit: 'kg',
    week: spread(22),
    lastWeek: 20.7,
    supplier: 'IGA',
  },
  {
    id: 'beef',
    name: 'Ground beef',
    category: 'meat',
    unit: 'kg',
    week: spread(15),
    lastWeek: 15.2,
    supplier: 'Costco',
  },
  {
    id: 'cucumbers',
    name: 'Cucumbers',
    category: 'produce',
    unit: 'kg',
    week: spread(12),
    lastWeek: 12.3,
    supplier: 'Maxi',
  },
  {
    id: 'pita',
    name: 'Pita',
    category: 'pantry',
    unit: 'each',
    week: spread(180),
    lastWeek: 168,
    supplier: 'Costco',
  },
  {
    id: 'onion',
    name: 'Red onion',
    category: 'produce',
    unit: 'kg',
    week: spread(14),
    lastWeek: 13.6,
    supplier: 'Maxi',
  },
  {
    id: 'rice',
    name: 'Rice',
    category: 'pantry',
    unit: 'kg',
    week: spread(24),
    lastWeek: 24.4,
    supplier: 'Costco',
  },
  {
    id: 'grape-leaves',
    name: 'Grape leaves',
    category: 'produce',
    unit: 'kg',
    week: spread(6),
    lastWeek: 5.4,
    supplier: 'Costco',
  },
]

export type Period = 7 | 14

const START = new Date(2026, 9, 12) // Monday, October 12

export type DayPoint = { date: Date; label: string; value: number; busy: boolean }

// The forecast for each day of the period: the weekly pattern repeated from Monday Oct 12.
export function dailyForecast(ingredient: Ingredient, period: Period): DayPoint[] {
  const busiest = Math.max(...ingredient.week)
  return Array.from({ length: period }, (_, i) => {
    const date = new Date(START)
    date.setDate(START.getDate() + i)
    const value = ingredient.week[i % 7]
    return { date, label: DAYS[i % 7], value, busy: value === busiest }
  })
}
