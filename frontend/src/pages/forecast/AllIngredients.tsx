// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { MagnifyingGlass } from '@phosphor-icons/react'
import {
  busiestDay,
  formatAmount,
  INGREDIENTS,
  lastPeriod,
  needed,
  trend,
  TREND_LABELS,
  weekChange,
  type Ingredient,
  type Period,
  type Trend,
} from './forecastData'
import { Difference, FoodTile } from './parts'

type Filter = Trend | 'all'
const FILTERS: Filter[] = ['all', 'up', 'steady', 'down']

function TrendFilter({ value, onChange }: { value: Filter; onChange: (filter: Filter) => void }) {
  return (
    <div className="fc-chips" role="group" aria-label="Filter by trend">
      {FILTERS.map((option) => {
        const count =
          option === 'all'
            ? INGREDIENTS.length
            : INGREDIENTS.filter((i) => trend(i) === option).length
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
  ingredient,
  period,
  selected,
  onSelect,
}: {
  ingredient: Ingredient
  period: Period
  selected: boolean
  onSelect: () => void
}) {
  return (
    <tr className={selected ? 'on' : ''}>
      <td>
        <button
          type="button"
          className="fc-row-name"
          onClick={onSelect}
          aria-label={`Show the forecast for ${ingredient.name}`}
        >
          <FoodTile ingredient={ingredient} small />
          <strong>{ingredient.name}</strong>
        </button>
      </td>
      <td className="num phone-hide">
        {formatAmount(lastPeriod(ingredient, period), ingredient.unit)}
      </td>
      <td className="num">
        <strong>{formatAmount(needed(ingredient, period), ingredient.unit)}</strong>
      </td>
      <td className="num">
        <Difference ingredient={ingredient} period={period} />
      </td>
      <td className="center phone-hide">{busiestDay(ingredient)}</td>
      <td className="phone-hide">
        <span className={`fc-status ${trend(ingredient)}`}>{TREND_LABELS[trend(ingredient)]}</span>
      </td>
    </tr>
  )
}

export function AllIngredients({
  period,
  selectedId,
  onSelect,
}: {
  period: Period
  selectedId: string
  onSelect: (id: string) => void
}) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<Filter>('all')
  const q = query.trim().toLowerCase()
  const shown = INGREDIENTS.filter((i) => filter === 'all' || trend(i) === filter)
    .filter((i) => i.name.toLowerCase().includes(q))
    .sort((a, b) => weekChange(b) - weekChange(a))

  return (
    <section className="card fc-all" aria-labelledby="fc-all-title">
      <div className="fc-all-head">
        <div>
          <h2 id="fc-all-title">All ingredients</h2>
          <p className="label">
            All numbers are forecasts for the next {period} days, compared with last week. Biggest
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
          <TrendFilter value={filter} onChange={setFilter} />
        </div>
      </div>
      <div className="fc-table-wrap">
        <table className="fc-table">
          <thead>
            <tr>
              <th>Ingredient</th>
              <th className="num phone-hide">Last week</th>
              <th className="num">Forecast</th>
              <th className="num">Change</th>
              <th className="center phone-hide">Expected busiest day</th>
              <th className="phone-hide">Status</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((ingredient) => (
              <IngredientRow
                key={ingredient.id}
                ingredient={ingredient}
                period={period}
                selected={ingredient.id === selectedId}
                onSelect={() => onSelect(ingredient.id)}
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
