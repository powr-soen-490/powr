// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useMemo, useState } from 'react'
import { getUsageOverview, type UsageOverview } from '../api/usage'
import { Segmented } from '../components/Segmented'
import type { PageId } from '../layout/navigation'
import { DishForecast } from './DishForecast'
import { AllIngredients } from './forecast/AllIngredients'
import { ConfidenceNotice } from './forecast/ConfidenceNotice'
import { Coverage } from './forecast/Coverage'
import { Detail } from './forecast/Detail'
import { Change, FoodTile } from './forecast/parts'
import {
  formatAmount,
  periodLabel,
  PERIODS,
  summarize,
  type Period,
  type Summary,
} from './forecast/usageData'
import './Forecast.css'

const TOP_COUNT = 5
const periodText = (period: Period) => `${period} days`
const LOAD_ERROR = "Couldn't load the ingredient forecast. Refresh to try again."

function TopIngredients({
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
  return (
    <div className="fc-top" role="group" aria-label="Most used ingredients">
      {summaries.slice(0, TOP_COUNT).map((summary) => (
        <button
          key={summary.ingredient.id}
          type="button"
          className={`fc-top-card ${summary.ingredient.id === selectedId ? 'on' : ''}`}
          aria-pressed={summary.ingredient.id === selectedId}
          onClick={() => onSelect(summary.ingredient.id)}
        >
          <span className="fc-top-name">
            <FoodTile name={summary.ingredient.name} small /> {summary.ingredient.name}
          </span>
          <span className="fc-top-need">{formatAmount(summary.needed, summary.unit)} forecast</span>
          <Change summary={summary} against={`last ${period} days`} />
        </button>
      ))}
    </div>
  )
}

// What the page says when there is nothing to forecast yet, and what to do about it.
function Empty({
  overview,
  onNavigate,
}: {
  overview: UsageOverview
  onNavigate?: (page: PageId) => void
}) {
  if (overview.ingredients.length > 0) {
    return (
      <section className="card fc-dishes">
        <h2>No ingredient forecast yet</h2>
        <p>
          Ingredient usage is ready. The forecast appears after the next forecast run (see
          Settings).
        </p>
      </section>
    )
  }
  return (
    <section className="card fc-dishes">
      <h2>No ingredient usage yet</h2>
      <p>
        Usage is worked out from your sales and your recipes. Add recipes to your dishes to see it
        here.
      </p>
      {onNavigate && (
        <button
          type="button"
          className="btn btn-primary fc-detail-action"
          onClick={() => onNavigate('menu')}
        >
          Go to Menu Mapping
        </button>
      )}
    </section>
  )
}

function useUsageOverview() {
  const [overview, setOverview] = useState<UsageOverview>()
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    getUsageOverview()
      .then((found) => {
        if (active) setOverview(found)
      })
      .catch(() => {
        if (active) setError(LOAD_ERROR)
      })
    return () => {
      active = false
    }
  }, [])
  return { overview, error }
}

// The live forecast run did not beat "same as last week" in its backtest (issue #164).
const lowConfidence = (overview: UsageOverview | undefined) => overview?.run?.low_confidence

export function Forecast({ onNavigate }: { onNavigate?: (page: PageId) => void }) {
  const { overview, error } = useUsageOverview()
  const [period, setPeriod] = useState<Period>(7)
  const [chosenId, setChosenId] = useState('')
  const [showDishes, setShowDishes] = useState(false)
  const trainingEnd = overview?.run?.training_end
  const summaries = useMemo(
    () =>
      overview && trainingEnd
        ? overview.ingredients.map((ingredient) =>
            summarize(ingredient, { trainingEnd, historyEnd: overview.history_end }, period),
          )
        : [],
    [overview, trainingEnd, period],
  )
  const selected = summaries.find((s) => s.ingredient.id === chosenId) ?? summaries[0]

  if (showDishes) return <DishForecast onBack={() => setShowDishes(false)} />

  return (
    <>
      <header className="fc-header">
        <div>
          {trainingEnd && <p className="fc-kicker">{periodLabel(trainingEnd, period)}</p>}
          <h1>Forecast</h1>
          <p className="subtitle">
            What your kitchen is expected to use, from your sales and recipes.
          </p>
        </div>
        <div className="fc-header-actions">
          <button type="button" className="btn btn-primary" onClick={() => setShowDishes(true)}>
            View dish forecasts
          </button>
          <Segmented
            label="Forecast period"
            options={PERIODS.map(periodText)}
            value={periodText(period)}
            onChange={(option) => setPeriod(Number.parseInt(option, 10) as Period)}
          />
        </div>
      </header>

      {error && <p role="alert">{error}</p>}
      {!error && overview === undefined && <p>Loading the ingredient forecast...</p>}
      <ConfidenceNotice show={lowConfidence(overview)} />
      {overview?.coverage && overview.ingredients.length > 0 && (
        <Coverage coverage={overview.coverage} onNavigate={onNavigate} />
      )}
      {overview && !selected && <Empty overview={overview} onNavigate={onNavigate} />}
      {selected && (
        <>
          <TopIngredients
            summaries={summaries}
            period={period}
            selectedId={selected.ingredient.id}
            onSelect={setChosenId}
          />
          <Detail summary={selected} period={period} />
          <AllIngredients
            summaries={summaries}
            period={period}
            selectedId={selected.ingredient.id}
            onSelect={(id) => {
              setChosenId(id)
              window.scrollTo({ top: 0, behavior: 'smooth' })
            }}
          />
        </>
      )}
    </>
  )
}
