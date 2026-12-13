// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { Segmented } from '../../components/Segmented'
import { dailyForecast, INGREDIENTS, type Period } from '../forecast/forecastData'

// The ingredient the kitchen uses most (the first card on the Forecast page).
const INGREDIENT = INGREDIENTS[0]
const OPTIONS: Record<string, Period> = { '14 days': 14, '7 days': 7 }
// Mock likely range until the forecasting API gives one (U-S #7): 15% either side.
const SPREAD = 0.15
// Days at 80% of the busiest day or more are drawn dark, like the busy days in the mockup.
const BUSY_SHARE = 0.8

// Home's forecast card: how much of the top ingredient the kitchen will use each day.
// Bar = expected use, thin line = likely range.
export function IngredientForecast() {
  const [option, setOption] = useState('14 days')
  const days = dailyForecast(INGREDIENT, OPTIONS[option])
  const top = Math.max(...days.map((day) => day.value)) * (1 + SPREAD)
  const busiest = Math.max(...days.map((day) => day.value))
  const unit = INGREDIENT.unit === 'each' ? '' : ` ${INGREDIENT.unit}`
  const busyDays = [
    ...new Set(days.filter((day) => day.value >= busiest * BUSY_SHARE).map((day) => day.label)),
  ]

  return (
    <section className="card home-forecast" aria-labelledby="home-forecast-title">
      <div className="home-card-head">
        <div>
          <h2 id="home-forecast-title" className="home-card-title">
            {INGREDIENT.name} · ingredient forecast
          </h2>
          <p className="label home-card-caption">
            {INGREDIENT.unit === 'each' ? INGREDIENT.name : INGREDIENT.unit} per day, next{' '}
            {OPTIONS[option]} days · bar = expected, line = likely range
          </p>
        </div>
        <Segmented
          label="Forecast length"
          options={Object.keys(OPTIONS)}
          value={option}
          onChange={setOption}
        />
      </div>
      <div
        className="home-forecast-chart"
        role="img"
        aria-label={`${INGREDIENT.name} needed each day for the next ${OPTIONS[option]} days: from ${Math.min(...days.map((day) => day.value))} to ${busiest}${unit}, busiest on ${busyDays.join(', ')}`}
        style={{ gridTemplateColumns: `repeat(${days.length}, minmax(0, 1fr))` }}
      >
        {days.map((day) => {
          const busy = day.value >= busiest * BUSY_SHARE
          return (
            <div key={day.date.toISOString()} className={`home-forecast-day${busy ? ' busy' : ''}`}>
              <span className="home-forecast-value">{day.value}</span>
              <span className="home-forecast-plot">
                <span
                  className="home-forecast-range"
                  style={{
                    bottom: `${((day.value * (1 - SPREAD)) / top) * 100}%`,
                    height: `${((day.value * 2 * SPREAD) / top) * 100}%`,
                  }}
                />
                <span
                  className="home-forecast-bar"
                  style={{ height: `${(day.value / top) * 100}%` }}
                />
              </span>
              <span className="home-forecast-date">{day.date.getDate()}</span>
            </div>
          )
        })}
      </div>
    </section>
  )
}
