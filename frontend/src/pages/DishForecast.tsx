// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useMemo, useState } from 'react'
import { MagnifyingGlass } from '@phosphor-icons/react'
import { getLatestForecast, type ForecastPoint, type LatestForecast } from '../api/forecast'
import { Segmented } from '../components/Segmented'
import { ConfidenceNotice } from './forecast/ConfidenceNotice'
import './Forecast.css'

const dateLabel = (day: string) =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    timeZone: 'UTC',
  })
const holidayLabel = (holiday: string) => holiday.replaceAll('_', ' ')
const quantity = (value: string) =>
  Number(value).toLocaleString('en-US', { maximumFractionDigits: 2 })
const dayLabel = (day: string) =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    timeZone: 'UTC',
  })

interface Dish {
  id: string
  name: string
  points: ForecastPoint[]
}

const total = (points: ForecastPoint[]) => points.reduce((sum, point) => sum + Number(point.p50), 0)
const isLowConfidence = (points: ForecastPoint[]) => points.some((point) => point.low_confidence)

function busiest(points: ForecastPoint[]) {
  return points.reduce((best, point) => (Number(point.p50) > Number(best.p50) ? point : best))
}

function Chart({
  points,
  name,
  period,
}: {
  points: ForecastPoint[]
  name: string
  period: number
}) {
  const width = 700
  const height = 300
  const pad = 24
  const bottom = height - 36
  const max = Math.max(1, ...points.map((point) => Number(point.p90)))
  const x = (index: number) => pad + (index * (width - 2 * pad)) / Math.max(1, points.length - 1)
  const y = (value: string) => bottom - (Number(value) / max) * (bottom - pad)
  const band = [
    ...points.map((point, index) => `${x(index)},${y(point.p90)}`),
    ...points.map((point, index) => `${x(index)},${y(point.p10)}`).reverse(),
  ].join(' ')
  const median = points.map((point, index) => `${x(index)},${y(point.p50)}`).join(' ')

  return (
    <figure className="fc-chart">
      <div className="fc-chart-head label">
        <figcaption>Daily estimate and P10–P90 range</figcaption>
        <span className="fc-chart-key">
          <i /> Holiday
        </span>
      </div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={`${period}-day forecast for ${name}`}
      >
        <polygon className="fc-range" points={band} data-testid="forecast-band" />
        {points.map((point, index) => (
          <rect
            key={point.business_date}
            className="fc-bar"
            x={x(index) - 13}
            y={y(point.p50)}
            width="26"
            height={bottom - y(point.p50)}
            rx="4"
          />
        ))}
        <polyline className="fc-median" points={median} />
        {points.map(
          (point, index) =>
            point.holiday && (
              <g key={point.business_date} data-testid="holiday-marker">
                <line
                  className="fc-holiday-line"
                  x1={x(index)}
                  x2={x(index)}
                  y1={pad}
                  y2={bottom}
                />
                <circle className="fc-holiday-dot" cx={x(index)} cy={y(point.p50)} r="5">
                  <title>
                    {dateLabel(point.business_date)}: {holidayLabel(point.holiday)}
                  </title>
                </circle>
              </g>
            ),
        )}
        {points.map((point, index) => (
          <text
            key={point.business_date}
            x={x(index)}
            y={height - 5}
            textAnchor="middle"
            className="fc-day fc-dish-day"
          >
            {index === 0 || index === points.length - 1 || index % (period === 7 ? 1 : 2) === 0
              ? dateLabel(point.business_date)
              : ''}
          </text>
        ))}
      </svg>
    </figure>
  )
}

type DishPickerProps = {
  dishes: Dish[]
  selectedId: string
  onSelect: (id: string) => void
}

// The busiest dishes as cards; picking one shows its forecast.
function TopDishes({ dishes, selectedId, onSelect }: DishPickerProps) {
  return (
    <div className="fc-top fc-dish-top" role="group" aria-label="Top forecast dishes">
      {dishes.slice(0, 5).map((item) => (
        <button
          key={item.id}
          type="button"
          className={`fc-top-card ${item.id === selectedId ? 'on' : ''}`}
          aria-pressed={item.id === selectedId}
          onClick={() => onSelect(item.id)}
        >
          <span className="fc-top-name">{item.name}</span>
          <span className="fc-top-need">
            {quantity(String(total(item.points)))} total daily estimates
          </span>
          {isLowConfidence(item.points) && (
            <span className="fc-top-confidence">Low confidence</span>
          )}
        </button>
      ))}
    </div>
  )
}

// The selected dish's totals and chart.
function DishDetail({
  dish,
  period,
  trainingEnd,
}: {
  dish: Dish
  period: number
  trainingEnd: string
}) {
  const { points } = dish
  return (
    <section className="card fc-detail" aria-label="Dish forecast">
      <div className="fc-detail-text">
        <h2>
          {dish.name} over the next {period} days
        </h2>
        <p className="label">Training through {dateLabel(trainingEnd)}. Dates shown in UTC.</p>
        {isLowConfidence(points) && (
          <p className="fc-confidence" role="status">
            Low confidence: this dish has limited sales history.
          </p>
        )}
        <dl className="fc-stats">
          <div>
            <dt>Sum of daily P50 estimates</dt>
            <dd>{quantity(String(total(points)))}</dd>
          </div>
          <div>
            <dt>Expected busiest day</dt>
            <dd>{dayLabel(busiest(points).business_date)}</dd>
          </div>
          <div>
            <dt>Confidence</dt>
            <dd>{isLowConfidence(points) ? 'Low' : 'Standard'}</dd>
          </div>
          <div className="accent">
            <dt>Holiday days</dt>
            <dd>{points.filter((point) => point.holiday).length}</dd>
          </div>
        </dl>
      </div>
      <Chart name={dish.name} points={points} period={period} />
    </section>
  )
}

// Every dish with its total, searchable by name.
function AllDishes({ dishes, selectedId, onSelect }: DishPickerProps) {
  const [query, setQuery] = useState('')
  const matchingDishes = dishes.filter((item) =>
    item.name.toLowerCase().includes(query.trim().toLowerCase()),
  )
  return (
    <section className="card fc-all" aria-labelledby="fc-all-title">
      <div className="fc-all-head">
        <div>
          <h2 id="fc-all-title">All dishes</h2>
          <p className="label">Sum of daily P50 estimates over the selected period.</p>
        </div>
        <label className="fc-search">
          <MagnifyingGlass size={18} aria-hidden="true" />
          <input
            type="search"
            placeholder="Search dishes"
            aria-label="Search dishes"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </label>
      </div>
      <div className="fc-table-wrap">
        <table className="fc-table" aria-label="All dishes">
          <thead>
            <tr>
              <th>Dish</th>
              <th className="num">Daily estimates total</th>
              <th>Expected busiest day</th>
              <th>Confidence</th>
            </tr>
          </thead>
          <tbody>
            {matchingDishes.map((item) => (
              <tr key={item.id} className={item.id === selectedId ? 'on' : ''}>
                <td>
                  <button
                    className="fc-row-name"
                    type="button"
                    onClick={() => {
                      onSelect(item.id)
                      window.scrollTo({ top: 0, behavior: 'smooth' })
                    }}
                  >
                    <strong>{item.name}</strong>
                  </button>
                </td>
                <td className="num">{quantity(String(total(item.points)))}</td>
                <td>{dayLabel(busiest(item.points).business_date)}</td>
                <td>{isLowConfidence(item.points) ? 'Low confidence' : 'Standard'}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {matchingDishes.length === 0 && (
          <p className="fc-empty label">No dishes match your search.</p>
        )}
      </div>
    </section>
  )
}

// The selected dish, day by day.
function DailyForecast({ dish }: { dish: Dish }) {
  const { points } = dish
  return (
    <section className="card fc-dishes" aria-labelledby="fc-daily-title">
      <h2 id="fc-daily-title">Daily forecast for {dish.name}</h2>
      <div className="fc-table-wrap">
        <table className="fc-forecast-table" aria-label="Daily forecast">
          <thead>
            <tr>
              <th>Date</th>
              <th>P10</th>
              <th>P50</th>
              <th>P90</th>
              <th>Holiday</th>
              <th>Confidence</th>
            </tr>
          </thead>
          <tbody>
            {points.map((point) => (
              <tr key={point.business_date}>
                <td>{dateLabel(point.business_date)}</td>
                <td>{quantity(point.p10)}</td>
                <td>{quantity(point.p50)}</td>
                <td>{quantity(point.p90)}</td>
                <td>{point.holiday ? holidayLabel(point.holiday) : '—'}</td>
                <td>{point.low_confidence ? 'Low confidence' : 'Standard'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

export function DishForecast({ onBack }: { onBack: () => void }) {
  const [result, setResult] = useState<LatestForecast | null | undefined>(undefined)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState('')
  const [period, setPeriod] = useState<7 | 14>(14)

  useEffect(() => {
    let active = true
    getLatestForecast()
      .then((data) => {
        if (active) setResult(data)
      })
      .catch(() => {
        if (active) setError("Couldn't load forecasts. Refresh to try again.")
      })
    return () => {
      active = false
    }
  }, [])

  const dishes = useMemo(() => {
    const items = new Map<string, Dish>()
    result?.forecasts.forEach((point) => {
      const item = items.get(point.item_id)
      if (item) item.points.push(point)
      else items.set(point.item_id, { id: point.item_id, name: point.item_name, points: [point] })
    })
    return [...items.values()]
      .map((item) => ({
        ...item,
        points: item.points
          .sort((a, b) => a.business_date.localeCompare(b.business_date))
          .slice(0, period),
      }))
      .sort((a, b) => total(b.points) - total(a.points) || a.name.localeCompare(b.name))
  }, [result, period])
  const dish = dishes.find((item) => item.id === selected) ?? dishes[0]
  const points = dish?.points ?? []

  return (
    <>
      <header className="fc-header">
        <div>
          {points.length > 0 && (
            <p className="fc-kicker">
              {dateLabel(points[0].business_date)} –{' '}
              {dateLabel(points[points.length - 1].business_date)}
            </p>
          )}
          <h1>Forecast</h1>
          <p className="subtitle">Expected daily dish sales over the next {period} days.</p>
        </div>
        <div className="fc-header-actions">
          <button type="button" className="btn btn-secondary" onClick={onBack}>
            Back to ingredients
          </button>
          {dishes.length > 0 && (
            <Segmented
              label="Forecast period"
              options={['7 days', '14 days']}
              value={`${period} days`}
              onChange={(option) => {
                if (dish) setSelected(dish.id)
                setPeriod(option === '7 days' ? 7 : 14)
              }}
            />
          )}
        </div>
      </header>
      {error && <p role="alert">{error}</p>}
      {!error && result === undefined && <p>Loading forecasts...</p>}
      {!error && result !== undefined && points.length === 0 && (
        <p>No forecasts are available yet. Import sales and wait for a scheduled run.</p>
      )}
      {result && dish && points.length > 0 && (
        <>
          <ConfidenceNotice show={result.low_confidence} />
          <TopDishes dishes={dishes.slice(0, 5)} selectedId={dish.id} onSelect={setSelected} />
          <DishDetail dish={dish} period={period} trainingEnd={result.training_end} />
          <AllDishes dishes={dishes} selectedId={dish.id} onSelect={setSelected} />
          <DailyForecast dish={dish} />
        </>
      )}
    </>
  )
}
