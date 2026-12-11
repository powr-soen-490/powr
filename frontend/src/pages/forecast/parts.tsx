// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { FoodPicture } from '../../components/FoodPicture'
import {
  changeTone,
  formatAmount,
  lastPeriod,
  needed,
  weekChange,
  type Ingredient,
  type Period,
} from './forecastData'

// Small pieces shared by the Forecast page's cards and table.

export function FoodTile({ ingredient, small }: { ingredient: Ingredient; small?: boolean }) {
  return (
    <FoodPicture
      name={ingredient.name}
      className={`fc-food ${ingredient.category}${small ? ' small' : ''}`}
    />
  )
}

export function Change({ ingredient }: { ingredient: Ingredient }) {
  const change = weekChange(ingredient)
  if (change === 0) return <span className="fc-change flat">Same as last week</span>
  return (
    <span className={`fc-change ${change > 0 ? 'up' : 'down'}`}>
      {change > 0 ? '▲' : '▼'} {Math.abs(change)}% vs last week
    </span>
  )
}

// How much more or less than the same days last week, e.g. "▲ 1.3 kg".
export function Difference({ ingredient, period }: { ingredient: Ingredient; period: Period }) {
  const diff = needed(ingredient, period) - lastPeriod(ingredient, period)
  if (Math.abs(diff) < 0.05) return <span className="fc-change flat">Same</span>
  return (
    <strong className={`fc-change ${changeTone(diff)}`}>
      {diff > 0 ? '▲' : '▼'} {formatAmount(Math.abs(diff), ingredient.unit)}
    </strong>
  )
}
