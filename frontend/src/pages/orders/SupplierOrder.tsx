// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { CheckCircle, Lock, Warning } from '@phosphor-icons/react'
import { FoodPicture } from '../../components/FoodPicture'
import {
  lineTotal,
  money,
  orderTotal,
  packText,
  plural,
  priceChange,
  qty,
  shortBy,
  type Line,
  type Order,
} from './orders'

export function FoodTile({ line }: { line: Line }) {
  return <FoodPicture name={line.ingredient} className={`orders-food ${line.category}`} />
}

// The pack price against last week, worded as a price so it is not read as usage. A rise costs
// the restaurant money, so it is red ▲; a drop is green ▼; "—" when there is no price to compare.
export function PriceChange({ line }: { line: Line }) {
  const change = priceChange(line)
  if (change === null) return <span className="orders-price flat">— No price last week</span>
  if (change === 0) return <span className="orders-price flat">Price same as last week</span>
  const up = change > 0
  return (
    <span className={`orders-price ${up ? 'up' : 'down'}`}>
      <span aria-hidden="true">{up ? '▲' : '▼'} </span>
      <span className="visually-hidden">{up ? 'Up' : 'Down'}: </span>
      Price {up ? '+' : '−'}
      {Math.abs(change)}% vs last week
    </span>
  )
}

// What the order is compared to the suggestion, beside the quantity box. Both texts get the same
// width (orders-qty-note), so changing a quantity never resizes the table's columns.
export function QtyNote({ line }: { line: Line }) {
  if (line.edited === undefined)
    return (
      <span className="label orders-qty-note">
        Suggested {plural(line.suggested, line.pack.name)}
      </span>
    )
  return (
    <span className="orders-changed orders-qty-note">You changed it (was {line.suggested})</span>
  )
}

export function QtyInput({
  line,
  locked,
  onChange,
}: {
  line: Line
  locked: boolean
  onChange: (value: number) => void
}) {
  if (locked) return <strong>{qty(line)}</strong>
  return (
    <input
      className={`input orders-qty ${line.edited === undefined ? '' : 'changed'}`}
      type="number"
      min={0}
      step={1}
      inputMode="numeric"
      value={qty(line)}
      aria-label={`${line.pack.name}s of ${line.ingredient}`}
      onChange={(e) => {
        const value = Number(e.target.value)
        if (Number.isInteger(value) && value >= 0) onChange(value)
      }}
    />
  )
}

function MinimumTag({ order }: { order: Order }) {
  if (order.approved) {
    return (
      <span className="orders-tag locked">
        <Lock size={16} weight="bold" aria-hidden="true" /> Approved · locked
      </span>
    )
  }
  const missing = shortBy(order)
  if (missing > 0) {
    return (
      <span className="orders-tag warning">
        <Warning size={16} weight="bold" aria-hidden="true" /> {money(missing)} below the{' '}
        {money(order.minimum)} minimum
      </span>
    )
  }
  return (
    <span className="orders-tag ok">
      <CheckCircle size={16} weight="bold" aria-hidden="true" /> Meets the order minimum
    </span>
  )
}

// One supplier's order: header, the lines with what the forecast suggests, and the total.
export function SupplierOrder({
  order,
  onChangeQty,
  onReset,
  onApprove,
}: {
  order: Order
  onChangeQty: (ingredient: string, value: number) => void
  onReset: () => void
  onApprove: () => void
}) {
  const changed = order.lines.some((line) => line.edited !== undefined)
  return (
    <section className="card orders-card" aria-labelledby={`order-${order.id}`}>
      <header className="orders-card-head">
        <div>
          <h2 id={`order-${order.id}`} className="orders-card-title">
            {order.vendor}
          </h2>
          <p className="label">
            Delivery {order.delivery} ·{' '}
            {order.minimum ? `Order minimum ${money(order.minimum)}` : 'No order minimum'} · Lead
            time {plural(order.leadDays, 'day')}
          </p>
        </div>
        <MinimumTag order={order} />
      </header>

      <div className="orders-table-wrap">
        <table className="orders-table">
          <thead>
            <tr>
              <th>Ingredient</th>
              <th className="phone-hide">Why</th>
              <th className="phone-hide">14-day need</th>
              <th>Order</th>
              <th className="orders-number">Total</th>
            </tr>
          </thead>
          <tbody>
            {order.lines.map((line) => (
              <tr key={line.ingredient} className={line.edited === undefined ? '' : 'changed'}>
                <td>
                  <div className="orders-ingredient">
                    <FoodTile line={line} />
                    <div>
                      <strong>{line.ingredient}</strong>
                      <span className="label">{packText(line)}</span>
                      <PriceChange line={line} />
                    </div>
                  </div>
                </td>
                <td className="label phone-hide">{line.why}</td>
                <td className="phone-hide">{line.need}</td>
                <td>
                  <div className="orders-qty-cell">
                    <QtyInput
                      line={line}
                      locked={order.approved}
                      onChange={(value) => onChangeQty(line.ingredient, value)}
                    />
                    {!order.approved && <QtyNote line={line} />}
                  </div>
                </td>
                <td className="orders-number">
                  <strong>{money(lineTotal(line))}</strong>
                </td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="orders-total-row">
              {/* Split so the label still sits next to the total when a phone hides Why and need. */}
              <td colSpan={2} className="phone-hide" />
              <td colSpan={2} className="orders-number orders-total-label">
                Order total
              </td>
              <td className="orders-number">
                <strong className="orders-total">{money(orderTotal(order))}</strong>
              </td>
            </tr>
          </tfoot>
        </table>
      </div>

      {!order.approved && (
        <footer className="orders-card-foot">
          <div className="actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={onReset}
              disabled={!changed}
            >
              Reset to suggested
            </button>
            <button type="button" className="btn btn-primary" onClick={onApprove}>
              <CheckCircle size={18} aria-hidden="true" /> Approve order
            </button>
          </div>
        </footer>
      )}
    </section>
  )
}
