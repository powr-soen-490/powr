// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { MagnifyingGlass } from '@phosphor-icons/react'
import {
  busiestDay,
  formatAmount,
  TREND_LABELS,
  type Period,
  type Summary,
  type Trend,
} from './usageData'
import { Difference, FoodTile } from './parts'

type Filter = Trend | 'all'
const FILTERS: Filter[] = ['all', 'up', 'steady', 'down']

// Biggest increase first; ingredients that were not used before (no percent) lead.
const byChange = (a: Summary, b: Summary) => (b.change ?? Infinity) - (a.change ?? Infinity)

function TrendFilter({
  summaries,
  value,
  onChange,
}: {
  summaries: Summary[]
  value: Filter
  onChange: (filter: Filter) => void
}) {
  return (
    <div className="fc-chips" role="group" aria-label="Filter by trend">
      {FILTERS.map((option) => {
        const count =
          option === 'all' ? summaries.length : summaries.filter((s) => s.trend === option).length
        return (
          <button
            key={option}
            type="button"
            className={`fc-chip ${option} ${value === option ? 'on' : ''}`}
            aria-pressed={value === option}
            onClick={() => onChange(option)}
          >
            {option === 'all' ? 'All' : TREND_LABELS[option]} {count}
          </button>
        )
      })}
    </div>
  )
}

function IngredientRow({
  summary,
  selected,
  onSelect,
}: {
  summary: Summary
  selected: boolean
  onSelect: () => void
}) {
  const { ingredient, unit } = summary
  return (
    <tr className={selected ? 'on' : ''}>
      <td>
        <button
          type="button"
          className="fc-row-name"
          onClick={onSelect}
          aria-label={`Show the forecast for ${ingredient.name}`}
        >
          <FoodTile name={ingredient.name} small />
          <strong>{ingredient.name}</strong>
        </button>
      </td>
      <td className="num phone-hide">{formatAmount(summary.last, unit)}</td>
      <td className="num">
        <strong>{formatAmount(summary.needed, unit)}</strong>
      </td>
      <td className="num">
        <Difference summary={summary} />
      </td>
      <td className="center phone-hide">{busiestDay(summary.days)}</td>
      <td className="phone-hide">
        <span className={`fc-status ${summary.trend}`}>{TREND_LABELS[summary.trend]}</span>
      </td>
    </tr>
  )
}

export function AllIngredients({
  summaries,
  period,
  selectedId,
  onSelect,
}: {
  summaries: Summary[]
  period: Period
  selectedId: string
  onSelect: (id: string) => void
}) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<Filter>('all')
  const q = query.trim().toLowerCase()
  const shown = summaries
    .filter((s) => filter === 'all' || s.trend === filter)
    .filter((s) => s.ingredient.name.toLowerCase().includes(q))
    .sort(byChange)

  return (
    <section className="card fc-all" aria-labelledby="fc-all-title">
      <div className="fc-all-head">
        <div>
          <h2 id="fc-all-title">All ingredients</h2>
          <p className="label">
            Forecasts for the next {period} days, compared with the last {period} days. Biggest
            increase first.
          </p>
        </div>
        <div className="fc-filters">
          <label className="fc-search">
            <MagnifyingGlass size={18} aria-hidden="true" />
            <input
              type="search"
              placeholder="Search, e.g. feta"
              aria-label="Search ingredients"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <TrendFilter summaries={summaries} value={filter} onChange={setFilter} />
        </div>
      </div>
      <div className="fc-table-wrap">
        <table className="fc-table">
          <thead>
            <tr>
              <th>Ingredient</th>
              <th className="num phone-hide">Last {period} days</th>
              <th className="num">Forecast</th>
              <th className="num">Change</th>
              <th className="center phone-hide">Expected busiest day</th>
              <th className="phone-hide">Status</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((summary) => (
              <IngredientRow
                key={summary.ingredient.id}
                summary={summary}
                selected={summary.ingredient.id === selectedId}
                onSelect={() => onSelect(summary.ingredient.id)}
              />
            ))}
          </tbody>
        </table>
        {shown.length === 0 && (
          <p className="fc-empty label">
            No ingredients match.{' '}
            <button
              type="button"
              className="link"
              onClick={() => {
                setQuery('')
                setFilter('all')
              }}
            >
              Show all
            </button>
          </p>
        )}
      </div>
    </section>
  )
}
