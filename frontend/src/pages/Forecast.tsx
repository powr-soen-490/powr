// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useMemo, useState } from 'react'
import { getLatestForecast, type ForecastPoint, type LatestForecast } from '../api/forecast'
import './Forecast.css'

const dateLabel = (day: string) => new Date(`${day}T00:00:00Z`).toLocaleDateString('en-US', {
  month: 'short', day: 'numeric', timeZone: 'UTC',
})
const holidayLabel = (holiday: string) => holiday.replaceAll('_', ' ')
const quantity = (value: string) => Number(value).toLocaleString('en-US', { maximumFractionDigits: 2 })

function Chart({ points, name }: { points: ForecastPoint[]; name: string }) {
  const width = 700
  const height = 220
  const pad = 24
  const max = Math.max(1, ...points.map((point) => Number(point.p90)))
  const x = (index: number) => pad + index * (width - 2 * pad) / Math.max(1, points.length - 1)
  const y = (value: string) => height - pad - Number(value) / max * (height - 2 * pad)
  const band = [
    ...points.map((point, index) => `${x(index)},${y(point.p90)}`),
    ...points.map((point, index) => `${x(index)},${y(point.p10)}`).reverse(),
  ].join(' ')
  const median = points.map((point, index) => `${x(index)},${y(point.p50)}`).join(' ')

  return (
    <figure className="fc-chart">
      <figcaption>P50 forecast and P10–P90 range</figcaption>
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`14-day forecast for ${name}`}>
        <polygon className="fc-range" points={band} data-testid="forecast-band" />
        <polyline className="fc-median" points={median} />
        {points.map((point, index) => point.holiday && (
          <g key={point.business_date} data-testid="holiday-marker">
            <line className="fc-holiday-line" x1={x(index)} x2={x(index)} y1={pad} y2={height - pad} />
            <circle className="fc-holiday-dot" cx={x(index)} cy={y(point.p50)} r="5">
              <title>{dateLabel(point.business_date)}: {holidayLabel(point.holiday)}</title>
            </circle>
          </g>
        ))}
      </svg>
    </figure>
  )
}

export function Forecast() {
  const [result, setResult] = useState<LatestForecast | null | undefined>(undefined)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState('')

  useEffect(() => {
    let active = true
    getLatestForecast()
      .then((data) => { if (active) setResult(data) })
      .catch(() => { if (active) setError("Couldn't load forecasts. Refresh to try again.") })
    return () => { active = false }
  }, [])

  const dishes = useMemo(() => {
    const items = new Map<string, string>()
    result?.forecasts.forEach((point) => items.set(point.item_id, point.item_name))
    return [...items.entries()]
  }, [result])
  const itemId = dishes.some(([id]) => id === selected) ? selected : dishes[0]?.[0]
  const points = (result?.forecasts ?? [])
    .filter((point) => point.item_id === itemId)
    .sort((a, b) => a.business_date.localeCompare(b.business_date))
  const name = dishes.find(([id]) => id === itemId)?.[1] ?? ''

  return (
    <>
      <header className="fc-header">
        <div>
          <h1>Forecast</h1>
          <p className="subtitle">Expected daily dish sales over the next 14 days.</p>
        </div>
      </header>
      {error && <p role="alert">{error}</p>}
      {!error && result === undefined && <p>Loading forecasts...</p>}
      {!error && result !== undefined && points.length === 0 && (
        <p>No forecasts are available yet. Import sales and wait for a scheduled run.</p>
      )}
      {result && points.length > 0 && (
        <section className="card fc-dishes" aria-label="Dish forecast">
          <label>
            Dish{' '}
            <select value={itemId} onChange={(event) => setSelected(event.target.value)}>
              {dishes.map(([id, dish]) => <option key={id} value={id}>{dish}</option>)}
            </select>
          </label>
          <p className="label">Training through {dateLabel(result.training_end)}. Forecast dates shown in UTC.</p>
          {points.some((point) => point.low_confidence) && (
            <p className="fc-confidence" role="status">Low confidence: this dish has limited sales history.</p>
          )}
          <Chart name={name} points={points} />
          <div className="fc-table-wrap">
            <table className="fc-forecast-table">
              <thead><tr><th>Date</th><th>P10</th><th>P50</th><th>P90</th><th>Holiday</th><th>Confidence</th></tr></thead>
              <tbody>
                {points.map((point) => (
                  <tr key={point.business_date}>
                    <td>{dateLabel(point.business_date)}</td>
                    <td>{quantity(point.p10)}</td><td>{quantity(point.p50)}</td><td>{quantity(point.p90)}</td>
                    <td>{point.holiday ? holidayLabel(point.holiday) : '—'}</td>
                    <td>{point.low_confidence ? 'Low confidence' : 'Standard'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </>
  )
}
