// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { ArrowRight } from '@phosphor-icons/react'
import {
  busiestDay,
  changeTone,
  dailyForecast,
  formatAmount,
  needed,
  ORDER_BY,
  periodName,
  weekChange,
  type Ingredient,
  type Period,
} from './forecastData'
import { UsageChart } from './UsageChart'

// The selected ingredient: its numbers next to its daily chart.
export function Detail({
  ingredient,
  period,
  onViewOrder,
}: {
  ingredient: Ingredient
  period: Period
  onViewOrder?: () => void
}) {
  const change = weekChange(ingredient)
  return (
    <section className="card fc-detail" aria-labelledby="fc-detail-title">
      <div className="fc-detail-text">
        <h2 id="fc-detail-title">
          {ingredient.name} {periodName(period)}
        </h2>
        {ingredient.insight && <p className="label">{ingredient.insight}</p>}
        <dl className="fc-stats">
          <div>
            <dt>Forecast</dt>
            <dd>{formatAmount(needed(ingredient, period), ingredient.unit)}</dd>
          </div>
          <div className={`fc-stat-change ${changeTone(change)}`}>
            <dt>vs last week</dt>
            <dd>
              {change > 0 ? '+' : ''}
              {change}%
            </dd>
          </div>
          <div>
            <dt>Expected busiest day</dt>
            <dd>{busiestDay(ingredient)}</dd>
          </div>
          <div className="accent">
            <dt>Order by</dt>
            <dd>{ORDER_BY[ingredient.supplier]}</dd>
          </div>
        </dl>
        {onViewOrder && (
          <button type="button" className="btn btn-primary fc-detail-action" onClick={onViewOrder}>
            View {ingredient.supplier} order <ArrowRight size={18} aria-hidden="true" />
          </button>
        )}
      </div>
      <UsageChart ingredient={ingredient} days={dailyForecast(ingredient, period)} />
    </section>
  )
}
