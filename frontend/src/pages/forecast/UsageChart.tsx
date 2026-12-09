// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { formatAmount, parseDay, weekday, type Summary } from './usageData'

const HEIGHT = 270
const TOP = 24
const BOTTOM = 240
const WIDTH = 720

const UNIT_NAMES = { kg: 'Kilograms', L: 'Litres' } as const

function dayLabel(date: string, count: number): string {
  if (count <= 7) return weekday(date)
  return weekday(date).slice(0, 3)
}

// Daily forecast use as bars; the busiest day is gold so the peak stands out without reading
// numbers.
export function UsageChart({ summary }: { summary: Summary }) {
  const { ingredient, days, unit } = summary
  const max = Math.max(...days.map((d) => d.value), 0) || 1
  const slot = WIDTH / days.length
  const bar = Math.min(64, slot * 0.72)
  const y = (value: number) => BOTTOM - (value / max) * (BOTTOM - TOP)
  const peak = days.find((d) => d.busy)
  const what = unit === 'each' ? `${ingredient.name} used per day` : `${UNIT_NAMES[unit]} used per day`

  return (
    <figure className="fc-chart">
      <div className="fc-chart-head label">
        <span>{what} (forecast)</span>
        <span className="fc-chart-key"><i /> Busiest day</span>
      </div>
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={`${ingredient.name}: forecast use per day for ${days.length} days, busiest on ${peak ? weekday(peak.date) : 'none'}`}
      >
        <line x1="0" x2={WIDTH} y1={BOTTOM} y2={BOTTOM} stroke="var(--color-border-strong)" />
        {days.map((day, i) => {
          const x = i * slot + (slot - bar) / 2
          return (
            <g key={day.date}>
              <title>{`${parseDay(day.date).toDateString()}: ${formatAmount(day.value, unit)}`}</title>
              <rect x={x} y={y(day.value)} width={bar} height={BOTTOM - y(day.value)} rx={Math.min(6, bar / 4)} className={day.busy ? 'fc-bar busy' : 'fc-bar'} />
              <text x={x + bar / 2} y={y(day.value) - 8} textAnchor="middle" className={day.busy ? 'fc-value busy' : 'fc-value'}>
                {formatAmount(day.value, unit).replace(/ .*/, '')}
              </text>
              <text x={x + bar / 2} y={HEIGHT - 6} textAnchor="middle" className={day.busy ? 'fc-day busy' : 'fc-day'}>
                {dayLabel(day.date, days.length)}
              </text>
            </g>
          )
        })}
      </svg>
    </figure>
  )
}
