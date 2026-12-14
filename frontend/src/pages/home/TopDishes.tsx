// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { FoodIcon } from '../../components/FoodIcon'
import { dishPlaceholder } from '../../lib/dishPicture'

// Best sellers this month: they drive most of the ingredient usage, so they lead the forecast.
const DISHES = [
  {
    name: 'Chicken Souvlaki Plate',
    units: 820,
    change: 12,
    ingredients: ['Chicken thigh', 'Pita', 'Tzatziki'],
  },
  {
    name: 'Doner Gyro Pita',
    units: 760,
    change: 4,
    ingredients: ['Lamb leg', 'Pita', 'Red onion'],
  },
  {
    name: 'Horiatiki Salad',
    units: 540,
    change: -3,
    ingredients: ['Tomatoes', 'Cucumbers', 'Feta'],
  },
  { name: 'Dolmades', units: 310, change: 9, ingredients: ['Grape leaves', 'Rice', 'Lemon'] },
]

export function TopDishes({ onOpen }: { onOpen?: () => void }) {
  const max = Math.max(...DISHES.map((dish) => dish.units))
  return (
    <section className="card" aria-labelledby="home-dishes">
      <div className="home-card-head">
        <div>
          <h2 id="home-dishes" className="home-card-title">
            Top dishes this month
          </h2>
          <p className="label home-card-caption">What sold most, and what goes into it</p>
        </div>
        <span className="label">vs last month</span>
      </div>
      <ul className="home-list">
        {DISHES.map((dish) => {
          const down = dish.change < 0
          const content = (
            <>
              <span className="home-list-icon dish" aria-hidden="true">
                <FoodIcon {...dishPlaceholder(dish.name)} />
              </span>
              <span className="home-list-main">
                <strong>{dish.name}</strong>
                <span className="label">{dish.ingredients.join(' · ')}</span>
              </span>
              <span className="home-dish-sold">
                <span className="home-over-track" aria-hidden="true">
                  <span style={{ width: `${(dish.units / max) * 100}%` }} />
                </span>
                <span className="label">{dish.units} sold</span>
              </span>
              <span className={`home-change ${down ? 'down' : 'up'}`}>
                {down ? '▼' : '▲'} {Math.abs(dish.change)}%
              </span>
            </>
          )
          const label = `${dish.name}: ${dish.units} sold, ${down ? 'down' : 'up'} ${Math.abs(dish.change)}% vs last month`
          return (
            <li key={dish.name}>
              {onOpen ? (
                <button
                  type="button"
                  className="home-list-row home-dish-row"
                  onClick={onOpen}
                  aria-label={`${label}. Open in Menu Mapping`}
                >
                  {content}
                </button>
              ) : (
                <div className="home-list-row home-dish-row">{content}</div>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
