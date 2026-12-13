// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { DayPoint, Ingredient } from './forecastData'

const HEIGHT = 270
const TOP = 24
const BOTTOM = 240
const WIDTH = 720

// Full day names when there is room (7 days), short ones for 14 bars, dates for 30.
function dayLabel(day: DayPoint, count: number): string {
  if (count <= 7) return day.label
  if (count <= 14) return day.label.slice(0, 3)
  return day.date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
}

// Daily use as bars; the busiest days are gold so the peak stands out without reading numbers.
export function UsageChart({ ingredient, days }: { ingredient: Ingredient; days: DayPoint[] }) {
  const max = Math.max(...days.map((d) => d.value))
  const slot = WIDTH / days.length
  const bar = Math.min(64, slot * 0.72)
  const showValues = days.length <= 14
  const labelEvery = days.length <= 14 ? 1 : 7
  const y = (value: number) => BOTTOM - (value / max) * (BOTTOM - TOP)
  const peak = days.find((d) => d.busy)

  return (
    <figure className="fc-chart">
      <div className="fc-chart-head label">
        <span>
          {ingredient.unit === 'each'
            ? `${ingredient.name} used per day`
            : 'Kilograms used per day'}{' '}
          (forecast)
        </span>
        <span className="fc-chart-key">
          <i /> Expected busiest days
        </span>
      </div>
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={`${ingredient.name}: forecast use per day for ${days.length} days, busiest on ${peak?.label ?? 'none'}`}
      >
        <line x1="0" x2={WIDTH} y1={BOTTOM} y2={BOTTOM} stroke="var(--color-border-strong)" />
        {days.map((day, i) => {
          const x = i * slot + (slot - bar) / 2
          return (
            <g key={day.date.toISOString()}>
              <rect
                x={x}
                y={y(day.value)}
                width={bar}
                height={BOTTOM - y(day.value)}
                rx={Math.min(6, bar / 4)}
                className={day.busy ? 'fc-bar busy' : 'fc-bar'}
              />
              {showValues && (
                <text
                  x={x + bar / 2}
                  y={y(day.value) - 8}
                  textAnchor="middle"
                  className={day.busy ? 'fc-value busy' : 'fc-value'}
                >
                  {ingredient.unit === 'each'
                    ? day.value
                    : day.value.toFixed(day.value % 1 ? 1 : 0)}
                </text>
              )}
              {i % labelEvery === 0 && (
                <text
                  x={x + bar / 2}
                  y={HEIGHT - 6}
                  textAnchor="middle"
                  className={day.busy && labelEvery === 1 ? 'fc-day busy' : 'fc-day'}
                >
                  {dayLabel(day, days.length)}
                </text>
              )}
            </g>
          )
        })}
      </svg>
    </figure>
  )
}
