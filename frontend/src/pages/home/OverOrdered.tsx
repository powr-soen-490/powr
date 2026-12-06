// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { FoodPicture } from '../../components/FoodPicture'

// A picture per ingredient, as in the mockup: emoji, which Windows draws as Fluent Emoji (the
// style picked in docs/design/brand), as placeholders until a picture is uploaded (FoodPicture).
// The tile colour shows the kind of ingredient.
type Category = 'meat' | 'dairy' | 'produce'

// Ordered but not used last month, sorted by the money lost.
type OverOrderedItem = { ingredient: string; emoji: string; category: Category; kg: number; cost: number }

const OVER_ORDERED = ([
  { ingredient: 'Lamb leg', emoji: '🍖', category: 'meat', kg: 11, cost: 121 },
  { ingredient: 'Feta', emoji: '🧀', category: 'dairy', kg: 8, cost: 96 },
  { ingredient: 'Ground beef', emoji: '🥩', category: 'meat', kg: 5, cost: 40 },
  { ingredient: 'Greek yogurt', emoji: '🥣', category: 'dairy', kg: 4, cost: 24 },
  { ingredient: 'Tomatoes', emoji: '🍅', category: 'produce', kg: 7, cost: 18 },
] satisfies OverOrderedItem[]).sort((a, b) => b.cost - a.cost)

function OverOrderedRow({ item, maxCost, onOpen }: { item: OverOrderedItem; maxCost: number; onOpen?: () => void }) {
  const content = (
    <>
      <FoodPicture name={item.ingredient} placeholder={item.emoji} className={`home-over-icon ${item.category}`} />
      <span className="home-over-name">{item.ingredient}</span>
      <span className="home-over-track" aria-hidden="true">
        <span style={{ width: `${(item.cost / maxCost) * 100}%` }} />
      </span>
      <span className="label home-over-kg">{item.kg} kg</span>
      <strong className="home-over-cost">${item.cost}</strong>
    </>
  )
  if (!onOpen) return <div className="home-over-row">{content}</div>
  return (
    <button
      type="button"
      className="home-over-row"
      onClick={onOpen}
      aria-label={`${item.ingredient}: ${item.kg} kg over-ordered, $${item.cost} lost. Open in Vendors`}
    >
      {content}
    </button>
  )
}

// onOpen is left out when the Vendors page is off, and the rows are then plain text.
export function OverOrdered({ onOpen }: { onOpen?: () => void }) {
  const maxCost = Math.max(...OVER_ORDERED.map((item) => item.cost))
  return (
    <div className="card">
      <div className="home-card-head">
        <div>
          <h2 className="home-card-title">Most over-ordered</h2>
          <p className="label home-card-caption">Last 30 days · bought but not used</p>
        </div>
        <span className="label">Sorted by $ lost</span>
      </div>
      <ul className="home-over-ordered">
        {OVER_ORDERED.map((item) => (
          <li key={item.ingredient}>
            <OverOrderedRow item={item} maxCost={maxCost} onOpen={onOpen} />
          </li>
        ))}
      </ul>
    </div>
  )
}
