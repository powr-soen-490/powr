// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { FoodPicture } from '../../components/FoodPicture'
import { foodFor } from '../../lib/food'
import { changeTone, formatAmount, type Summary } from './usageData'

// Small pieces shared by the Forecast page's cards and table.

export function FoodTile({ name, small }: { name: string; small?: boolean }) {
  return (
    <FoodPicture name={name} className={`fc-food ${foodFor(name).kind}${small ? ' small' : ''}`} />
  )
}

export function Change({ summary, against }: { summary: Summary; against: string }) {
  const { change } = summary
  if (change === 0) return <span className="fc-change flat">Same as {against}</span>
  if (change === null) return <span className="fc-change up">New: none used {against}</span>
  return (
    <span className={`fc-change ${change > 0 ? 'up' : 'down'}`}>
      {change > 0 ? '▲' : '▼'} {Math.abs(change)}% vs {against}
    </span>
  )
}

// How much more or less than the same number of days before, e.g. "▲ 1.3 kg".
export function Difference({ summary }: { summary: Summary }) {
  const diff = summary.needed - summary.last
  const smallest = summary.unit === 'each' ? 0.5 : 0.05
  if (Math.abs(diff) < smallest) return <span className="fc-change flat">Same</span>
  return (
    <strong className={`fc-change ${changeTone(diff)}`}>
      {diff > 0 ? '▲' : '▼'} {formatAmount(Math.abs(diff), summary.unit)}
    </strong>
  )
}
