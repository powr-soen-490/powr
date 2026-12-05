// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { ArrowRight, MagnifyingGlass } from '@phosphor-icons/react'
import { FoodPicture } from '../components/FoodPicture'
import { Segmented } from '../components/Segmented'
import type { PageId } from '../layout/navigation'
import {
  busiestDay,
  dailyForecast,
  formatAmount,
  INGREDIENTS,
  lastPeriod,
  needed,
  ORDER_BY,
  periodLabel,
  periodName,
  PERIODS,
  TOP_IDS,
  trend,
  TREND_LABELS,
  weekChange,
  type Ingredient,
  type Period,
  type Trend,
} from './forecast/forecastData'
import { UsageChart } from './forecast/UsageChart'
import './Forecast.css'

const byId = (id: string) => INGREDIENTS.find((i) => i.id === id) ?? INGREDIENTS[0]
const periodText = (period: Period) => `${period} days`
const FILTERS: (Trend | 'all')[] = ['all', 'up', 'steady', 'down']

function FoodTile({ ingredient, small }: { ingredient: Ingredient; small?: boolean }) {
  return <FoodPicture name={ingredient.name} className={`fc-food ${ingredient.category}${small ? ' small' : ''}`} />
}

function Change({ ingredient }: { ingredient: Ingredient }) {
  const change = weekChange(ingredient)
  if (change === 0) return <span className="fc-change flat">Same as last week</span>
  return (
    <span className={`fc-change ${change > 0 ? 'up' : 'down'}`}>
      {change > 0 ? '▲' : '▼'} {Math.abs(change)}% vs last week
    </span>
  )
}

// Green when more is used than last week, red when less.
const changeTone = (change: number) => {
  if (change > 0) return 'up'
  return change < 0 ? 'down' : ''
}

// How much more or less than the same days last week, e.g. "▲ 1.3 kg".
function Difference({ ingredient, period }: { ingredient: Ingredient; period: Period }) {
  const diff = needed(ingredient, period) - lastPeriod(ingredient, period)
  if (Math.abs(diff) < 0.05) return <span className="fc-change flat">Same</span>
  return (
    <strong className={`fc-change ${changeTone(diff)}`}>
      {diff > 0 ? '▲' : '▼'} {formatAmount(Math.abs(diff), ingredient.unit)}
    </strong>
  )
}

function Detail({ ingredient, period, onViewOrder }: {
  ingredient: Ingredient
  period: Period
  onViewOrder?: () => void
}) {
  const change = weekChange(ingredient)
  return (
    <section className="card fc-detail" aria-labelledby="fc-detail-title">
      <div className="fc-detail-text">
        <h2 id="fc-detail-title">{ingredient.name} {periodName(period)}</h2>
        {ingredient.insight && <p className="label">{ingredient.insight}</p>}
        <dl className="fc-stats">
          <div><dt>Forecast</dt><dd>{formatAmount(needed(ingredient, period), ingredient.unit)}</dd></div>
          <div className={`fc-stat-change ${changeTone(change)}`}>
            <dt>vs last week</dt><dd>{change > 0 ? '+' : ''}{change}%</dd>
          </div>
          <div><dt>Expected busiest day</dt><dd>{busiestDay(ingredient)}</dd></div>
          <div className="accent"><dt>Order by</dt><dd>{ORDER_BY[ingredient.supplier]}</dd></div>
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

function AllIngredients({ period, selectedId, onSelect }: {
  period: Period
  selectedId: string
  onSelect: (id: string) => void
}) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<Trend | 'all'>('all')
  const q = query.trim().toLowerCase()
  const shown = INGREDIENTS
    .filter((i) => filter === 'all' || trend(i) === filter)
    .filter((i) => i.name.toLowerCase().includes(q))
    .sort((a, b) => weekChange(b) - weekChange(a))

  return (
    <section className="card fc-all" aria-labelledby="fc-all-title">
      <div className="fc-all-head">
        <div>
          <h2 id="fc-all-title">All ingredients</h2>
          <p className="label">All numbers are forecasts for the next {periodText(period)}, compared with last week. Biggest increase first.</p>
        </div>
        <div className="fc-filters">
          <label className="fc-search">
            <MagnifyingGlass size={18} aria-hidden="true" />
            <input type="search" placeholder="Search, e.g. feta" aria-label="Search ingredients" value={query} onChange={(e) => setQuery(e.target.value)} />
          </label>
          <div className="fc-chips" role="group" aria-label="Filter by trend">
            {FILTERS.map((option) => {
              const count = option === 'all' ? INGREDIENTS.length : INGREDIENTS.filter((i) => trend(i) === option).length
              return (
                <button
                  key={option}
                  type="button"
                  className={`fc-chip ${option} ${filter === option ? 'on' : ''}`}
                  aria-pressed={filter === option}
                  onClick={() => setFilter(option)}
                >
                  {option === 'all' ? 'All' : TREND_LABELS[option]} {count}
                </button>
              )
            })}
          </div>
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
              <tr key={ingredient.id} className={ingredient.id === selectedId ? 'on' : ''}>
                <td>
                  <button type="button" className="fc-row-name" onClick={() => onSelect(ingredient.id)} aria-label={`Show the forecast for ${ingredient.name}`}>
                    <FoodTile ingredient={ingredient} small />
                    <strong>{ingredient.name}</strong>
                  </button>
                </td>
                <td className="num phone-hide">{formatAmount(lastPeriod(ingredient, period), ingredient.unit)}</td>
                <td className="num"><strong>{formatAmount(needed(ingredient, period), ingredient.unit)}</strong></td>
                <td className="num"><Difference ingredient={ingredient} period={period} /></td>
                <td className="center phone-hide">{busiestDay(ingredient)}</td>
                <td className="phone-hide"><span className={`fc-status ${trend(ingredient)}`}>{TREND_LABELS[trend(ingredient)]}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
        {shown.length === 0 && (
          <p className="fc-empty label">
            No ingredients match.{' '}
            <button type="button" className="link" onClick={() => { setQuery(''); setFilter('all') }}>Show all</button>
          </p>
        )}
      </div>
    </section>
  )
}

export function Forecast({ onNavigate }: { onNavigate?: (page: PageId) => void }) {
  const [period, setPeriod] = useState<Period>(7)
  const [selectedId, setSelectedId] = useState(TOP_IDS[0])
  const selected = byId(selectedId)

  return (
    <>
      <header className="fc-header">
        <div>
          <p className="fc-kicker">{periodLabel(period)}</p>
          <h1>Forecast</h1>
          <p className="subtitle">What your kitchen will use, based on Toast sales and your recipes.</p>
        </div>
        <Segmented
          label="Forecast period"
          options={PERIODS.map(periodText)}
          value={periodText(period)}
          onChange={(option) => setPeriod(Number.parseInt(option, 10) as Period)}
        />
      </header>

      <div className="fc-top" role="group" aria-label="Most used ingredients">
        {TOP_IDS.map(byId).map((ingredient) => (
          <button
            key={ingredient.id}
            type="button"
            className={`fc-top-card ${ingredient.id === selectedId ? 'on' : ''}`}
            aria-pressed={ingredient.id === selectedId}
            onClick={() => setSelectedId(ingredient.id)}
          >
            <span className="fc-top-name"><FoodTile ingredient={ingredient} small /> {ingredient.name}</span>
            <span className="fc-top-need">{formatAmount(needed(ingredient, period), ingredient.unit)} forecast</span>
            <Change ingredient={ingredient} />
          </button>
        ))}
      </div>

      <Detail
        ingredient={selected}
        period={period}
        onViewOrder={onNavigate ? () => onNavigate('orders') : undefined}
      />

      <AllIngredients period={period} selectedId={selectedId} onSelect={(id) => {
        setSelectedId(id)
        window.scrollTo({ top: 0, behavior: 'smooth' })
      }} />
    </>
  )
}
