// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { Segmented } from '../components/Segmented'
import type { PageId } from '../layout/navigation'
import { DishForecast } from './DishForecast'
import { AllIngredients } from './forecast/AllIngredients'
import { Detail } from './forecast/Detail'
import {
  formatAmount,
  INGREDIENTS,
  needed,
  periodLabel,
  PERIODS,
  TOP_IDS,
  type Period,
} from './forecast/forecastData'
import { Change, FoodTile } from './forecast/parts'
import './Forecast.css'

const byId = (id: string) => INGREDIENTS.find((i) => i.id === id) ?? INGREDIENTS[0]
const periodText = (period: Period) => `${period} days`

function TopIngredients({
  period,
  selectedId,
  onSelect,
}: {
  period: Period
  selectedId: string
  onSelect: (id: string) => void
}) {
  return (
    <div className="fc-top" role="group" aria-label="Most used ingredients">
      {TOP_IDS.map(byId).map((ingredient) => (
        <button
          key={ingredient.id}
          type="button"
          className={`fc-top-card ${ingredient.id === selectedId ? 'on' : ''}`}
          aria-pressed={ingredient.id === selectedId}
          onClick={() => onSelect(ingredient.id)}
        >
          <span className="fc-top-name">
            <FoodTile ingredient={ingredient} small /> {ingredient.name}
          </span>
          <span className="fc-top-need">
            {formatAmount(needed(ingredient, period), ingredient.unit)} forecast
          </span>
          <Change ingredient={ingredient} />
        </button>
      ))}
    </div>
  )
}

export function Forecast({ onNavigate }: { onNavigate?: (page: PageId) => void }) {
  const [period, setPeriod] = useState<Period>(7)
  const [selectedId, setSelectedId] = useState(TOP_IDS[0])
  const [showDishes, setShowDishes] = useState(false)

  if (showDishes) return <DishForecast onBack={() => setShowDishes(false)} />

  return (
    <>
      <header className="fc-header">
        <div>
          <p className="fc-kicker">{periodLabel(period)}</p>
          <h1>Forecast</h1>
          <p className="subtitle">An example of what your kitchen may use.</p>
          <p className="label">Ingredient forecasts are sample data, not your sales.</p>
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

      <TopIngredients period={period} selectedId={selectedId} onSelect={setSelectedId} />

      <Detail
        ingredient={byId(selectedId)}
        period={period}
        onViewOrder={onNavigate ? () => onNavigate('orders') : undefined}
      />

      <AllIngredients
        period={period}
        selectedId={selectedId}
        onSelect={(id) => {
          setSelectedId(id)
          window.scrollTo({ top: 0, behavior: 'smooth' })
        }}
      />
    </>
  )
}
