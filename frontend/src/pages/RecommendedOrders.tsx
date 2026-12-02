// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { Segmented } from '../components/Segmented'
import {
  INITIAL_ORDERS,
  money,
  orderStatus,
  orderTotal,
  plural,
  STATUS_LABELS,
  shortBy,
  type Order,
} from './orders/orders'
import { FoodTile, QtyInput, QtyNote, SupplierOrder } from './orders/SupplierOrder'
import './RecommendedOrders.css'

const VIEWS = ['By supplier', 'By ingredient']

type Actions = {
  changeQty: (orderId: string, ingredient: string, value: number) => void
  reset: (orderId: string) => void
  approve: (orderId: string) => void
}

function SupplierList({ orders, selectedId, onSelect }: {
  orders: Order[]
  selectedId: string
  onSelect: (id: string) => void
}) {
  const waiting = orders.filter((o) => !o.approved).length
  const weekTotal = orders.reduce((sum, o) => sum + orderTotal(o), 0)
  return (
    <div className="orders-side">
      <div className="orders-summary">
        <p>{plural(orders.length, 'order')} · {waiting} waiting approval</p>
        <p className="orders-summary-amount">{money(weekTotal)}</p>
        <p>Total this week</p>
      </div>
      {orders.map((order) => {
        const status = orderStatus(order)
        return (
          <button
            key={order.id}
            type="button"
            className={`orders-supplier ${order.id === selectedId ? 'on' : ''}`}
            aria-pressed={order.id === selectedId}
            onClick={() => onSelect(order.id)}
          >
            <span className="orders-supplier-top">
              <strong>{order.vendor}</strong>
              <span className={`orders-pill ${status}`}>{STATUS_LABELS[status]}</span>
            </span>
            <span className="label">Delivery {order.delivery} · <strong>{money(orderTotal(order))}</strong></span>
          </button>
        )
      })}
    </div>
  )
}

// One supplier at a time: the first is shown by default, clicking another switches to it.
function BySupplier({ orders, actions }: { orders: Order[]; actions: Actions }) {
  const [selectedId, setSelectedId] = useState(orders[0].id)
  const selected = orders.find((o) => o.id === selectedId) ?? orders[0]
  return (
    <div className="orders-layout">
      <SupplierList orders={orders} selectedId={selected.id} onSelect={setSelectedId} />
      <SupplierOrder
        order={selected}
        onChangeQty={(ingredient, value) => actions.changeQty(selected.id, ingredient, value)}
        onReset={() => actions.reset(selected.id)}
        onApprove={() => actions.approve(selected.id)}
      />
    </div>
  )
}

function ByIngredient({ orders, actions, onApproveAll }: { orders: Order[]; actions: Actions; onApproveAll: () => void }) {
  const rows = orders.flatMap((order) => order.lines.map((line) => ({ order, line })))
    .sort((a, b) => a.line.ingredient.localeCompare(b.line.ingredient))
  const belowMinimum = orders.filter((o) => shortBy(o) > 0)
  const drafts = orders.filter((o) => !o.approved).length
  return (
    <section className="card orders-card" aria-labelledby="orders-all">
      <header className="orders-card-head">
        <div>
          <h2 id="orders-all" className="orders-card-title">All ingredients</h2>
          <p className="label">{plural(rows.length, 'ingredient')} from {plural(orders.length, 'supplier')}</p>
        </div>
      </header>
      <div className="orders-table-wrap">
        <table className="orders-table">
          <thead><tr><th>Ingredient</th><th>Supplier</th><th>14-day need</th><th>Order</th><th>Status</th></tr></thead>
          <tbody>
            {rows.map(({ order, line }) => {
              const status = orderStatus(order)
              return (
                <tr key={line.ingredient} className={line.edited === undefined ? '' : 'changed'}>
                  <td>
                    <div className="orders-ingredient">
                      <FoodTile line={line} />
                      <strong>{line.ingredient}</strong>
                    </div>
                  </td>
                  <td>{order.vendor}</td>
                  <td>{line.need}</td>
                  <td>
                    <div className="orders-qty-cell">
                      <QtyInput line={line} locked={order.approved} onChange={(value) => actions.changeQty(order.id, line.ingredient, value)} />
                      {!order.approved && <QtyNote line={line} />}
                    </div>
                  </td>
                  <td><span className={`orders-pill ${status}`}>{STATUS_LABELS[status]}</span></td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <footer className="orders-card-foot">
        <div className="orders-warnings">
          {belowMinimum.map((o) => (
            <span key={o.id} className="orders-tag warning">
              {o.vendor} is {money(shortBy(o))} below its {money(o.minimum)} minimum
            </span>
          ))}
        </div>
        <button type="button" className="btn btn-primary" onClick={onApproveAll} disabled={drafts === 0}>
          Approve all orders
        </button>
      </footer>
    </section>
  )
}

export function RecommendedOrders() {
  const [view, setView] = useState(VIEWS[0])
  // Kept in the page until the orders API exists, so both views show the same edits.
  const [orders, setOrders] = useState(INITIAL_ORDERS)

  const update = (orderId: string, change: (order: Order) => Order) =>
    setOrders((current) => current.map((order) => (order.id === orderId ? change(order) : order)))

  const actions: Actions = {
    changeQty: (orderId, ingredient, value) => update(orderId, (order) => ({
      ...order,
      lines: order.lines.map((line) => line.ingredient === ingredient
        ? { ...line, edited: value === line.suggested ? undefined : value }
        : line),
    })),
    reset: (orderId) => update(orderId, (order) => ({
      ...order,
      lines: order.lines.map((line) => ({ ...line, edited: undefined })),
    })),
    approve: (orderId) => update(orderId, (order) => ({ ...order, approved: true })),
  }

  return (
    <>
      <header className="orders-header">
        <p className="orders-kicker">Week of October 13</p>
        <h1>Recommended orders</h1>
        <p className="subtitle">Built from your 14-day forecast. You always approve before anything is sent.</p>
      </header>
      <Segmented label="Group orders" options={VIEWS} value={view} onChange={setView} />
      {view === VIEWS[0]
        ? <BySupplier orders={orders} actions={actions} />
        : <ByIngredient orders={orders} actions={actions} onApproveAll={() => orders.forEach((o) => actions.approve(o.id))} />}
    </>
  )
}
