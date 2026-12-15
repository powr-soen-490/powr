// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import {
  busiestDay,
  changeTone,
  formatAmount,
  periodName,
  toDisplay,
  type Period,
  type Summary,
} from './usageData'
import { UsageChart } from './UsageChart'

// The selected ingredient: its numbers next to its daily chart.
export function Detail({ summary, period }: { summary: Summary; period: Period }) {
  const { ingredient, change, unit } = summary
  return (
    <section className="card fc-detail" aria-labelledby="fc-detail-title">
      <div className="fc-detail-text">
        <h2 id="fc-detail-title">
          {ingredient.name} {periodName(period)}
        </h2>
        <dl className="fc-stats">
          <div>
            <dt>Forecast</dt>
            <dd>{formatAmount(summary.needed, unit)}</dd>
          </div>
          <div className={`fc-stat-change ${changeTone(change)}`}>
            <dt>vs last {period} days</dt>
            <dd>{change === null ? 'New' : `${change > 0 ? '+' : ''}${change}%`}</dd>
          </div>
          <div>
            <dt>Last {period} days</dt>
            <dd>{formatAmount(summary.last, unit)}</dd>
          </div>
          <div>
            <dt>Expected busiest day</dt>
            <dd>{busiestDay(summary.days)}</dd>
          </div>
        </dl>
        {ingredient.dishes.length > 0 && (
          <p className="label">
            Used most in (last 30 days):{' '}
            {ingredient.dishes
              .map(
                (dish) =>
                  `${dish.dish_name} ${formatAmount(toDisplay(dish.quantity, ingredient), unit)}`,
              )
              .join(' · ')}
          </p>
        )}
      </div>
      <UsageChart summary={summary} />
    </section>
  )
}
