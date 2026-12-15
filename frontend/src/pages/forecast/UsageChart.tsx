// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { formatAmount, parseDay, weekday, type Summary } from './usageData'

const HEIGHT = 270
const TOP = 32
const BOTTOM = 236
const WIDTH = 720

const UNIT_NAMES = { kg: 'Kilograms', L: 'Litres' } as const
const SHORT = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric' })
const shortDate = (date: string) => SHORT.format(parseDay(date))

// Dates under the chart: one a week for the past, then the forecast's first and last days
// (and the middle one for 14 days), so the labels never run into each other.
function labelled(index: number, past: number, total: number): boolean {
  if (index < past) return index % 7 === 0 && index <= past - 7
  const day = index - past
  return day === 0 || index === total - 1 || day === 7
}

// The first and last dates sit inside the chart instead of being cut off at its edges.
function anchor(index: number, total: number): 'start' | 'middle' | 'end' {
  if (index === 0) return 'start'
  return index === total - 1 ? 'end' : 'middle'
}

// The last 30 days as grey bars (what was really used), then the forecast: a line for the
// middle estimate (P50) inside a band for the likely range (P10 to P90). The busiest forecast
// day is marked gold.
export function UsageChart({ summary }: { summary: Summary }) {
  const { ingredient, days, history, unit } = summary
  const past = history.length
  const total = past + days.length
  const max = Math.max(0, ...history.map((d) => d.value), ...days.map((d) => d.high)) || 1
  const slot = WIDTH / total
  const bar = Math.max(2, slot * 0.7)
  const x = (index: number) => index * slot + slot / 2
  const y = (value: number) => BOTTOM - (value / max) * (BOTTOM - TOP)
  const forecastX = (i: number) => x(past + i)
  const band = [
    ...days.map((d, i) => `${forecastX(i)},${y(d.high)}`),
    ...days.map((d, i) => `${forecastX(i)},${y(d.low)}`).reverse(),
  ].join(' ')
  const line = days.map((d, i) => `${forecastX(i)},${y(d.value)}`).join(' ')
  const peak = days.findIndex((d) => d.busy)
  const what = unit === 'each' ? `${ingredient.name} per day` : `${UNIT_NAMES[unit]} per day`
  const dates = [...history.map((d) => d.date), ...days.map((d) => d.date)]

  return (
    <figure className="fc-chart">
      <div className="fc-chart-head label">
        <span>{what}</span>
        <span className="fc-chart-key">
          <i className="past" /> Used <i className="line" /> Forecast <i className="band" /> Likely
          range
        </span>
      </div>
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={`${ingredient.name}: used per day over the last ${past} days, then the forecast for ${days.length} days, busiest on ${peak < 0 ? 'none' : weekday(days[peak].date)}`}
      >
        <line x1="0" x2={WIDTH} y1={BOTTOM} y2={BOTTOM} stroke="var(--color-border-strong)" />
        {past > 0 && (
          <>
            <text x="2" y="14" className="fc-day">
              Last {past} days
            </text>
            <line
              className="fc-boundary"
              x1={past * slot}
              x2={past * slot}
              y1={TOP - 14}
              y2={BOTTOM}
            />
          </>
        )}
        <text x={past * slot + 6} y="14" className="fc-day">
          Next {days.length} days
        </text>
        {history.map((day, i) => (
          <rect
            key={day.date}
            x={x(i) - bar / 2}
            y={y(day.value)}
            width={bar}
            height={BOTTOM - y(day.value)}
            rx={Math.min(3, bar / 4)}
            className="fc-bar past"
          >
            <title>{`${shortDate(day.date)}: ${formatAmount(day.value, unit)} used`}</title>
          </rect>
        ))}
        <polygon className="fc-range" points={band} data-testid="forecast-band" />
        <polyline className="fc-median" points={line} />
        {days.map((day, i) => (
          <circle
            key={day.date}
            cx={forecastX(i)}
            cy={y(day.value)}
            r={day.busy ? 6 : 3}
            className={day.busy ? 'fc-point busy' : 'fc-point'}
          >
            <title>{`${shortDate(day.date)}: ${formatAmount(day.value, unit)} expected (${formatAmount(day.low, unit)} to ${formatAmount(day.high, unit)})`}</title>
          </circle>
        ))}
        {peak >= 0 && (
          <text
            x={forecastX(peak)}
            y={y(days[peak].high) - 8}
            textAnchor="middle"
            className="fc-value busy"
          >
            {formatAmount(days[peak].value, unit)}
          </text>
        )}
        {dates.map(
          (date, i) =>
            labelled(i, past, total) && (
              <text
                key={date}
                x={anchor(i, total) === 'middle' ? x(i) : x(i) + (i === 0 ? -slot / 2 : slot / 2)}
                y={HEIGHT - 6}
                textAnchor={anchor(i, total)}
                className={i === past + peak ? 'fc-day busy' : 'fc-day'}
              >
                {shortDate(date)}
              </text>
            ),
        )}
      </svg>
    </figure>
  )
}
