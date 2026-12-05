// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { CircleNotch } from '@phosphor-icons/react'
import { DrawnCheck } from '../components/DrawnCheck'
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
import { useApproving } from './orders/useApproving'
import './RecommendedOrders.css'

const VIEWS = ['By supplier', 'By ingredient']

type Actions = {
  changeQty: (orderId: string, ingredient: string, value: number) => void
  reset: (orderId: string) => void
  approve: (orderId: string) => void
}

type Approving = ReturnType<typeof useApproving>

// An order's status. While the order is being approved it says so, then the check mark draws.
function StatusPill({ order, approving }: { order: Order; approving: Approving }) {
  if (approving.isApproving(order.id)) {
    return (
      <span className="orders-pill checking">
        <CircleNotch size={12} weight="bold" className="orders-spin" aria-hidden="true" /> Approving…
      </span>
    )
  }
  const status = orderStatus(order)
  const drawn = status === 'approved' && approving.isTicked(order.id)
  return (
    <span key={status} className={`orders-pill ${status}${drawn ? ' drawn' : ''}`}>
      {drawn && <DrawnCheck size={14} />}{STATUS_LABELS[status]}
    </span>
  )
}

// "Approve all orders", "Approving…" while the orders are ticked off, then a check mark and
// "All orders approved".
function ApproveAllButton({ orders, approving, onApproveAll, className }: {
  orders: Order[]
  approving: Approving
  onApproveAll: () => void
  className: string
}) {
  const waiting = orders.filter((o) => !o.approved).length
  let label = <>Approve all orders</>
  if (approving.busy) label = <>Approving…</>
  else if (waiting === 0) {
    label = <>{orders.some((o) => approving.isTicked(o.id)) && <DrawnCheck size={18} />}All orders approved</>
  }
  return (
    <button type="button" className={className} onClick={onApproveAll} disabled={waiting === 0 || approving.busy}>
      {label}
    </button>
  )
}

function SupplierList({ orders, selectedId, onSelect, onApproveAll, approving }: {
  orders: Order[]
  selectedId: string
  onSelect: (id: string) => void
  onApproveAll: () => void
  approving: Approving
}) {
  const waiting = orders.filter((o) => !o.approved).length
  const weekTotal = orders.reduce((sum, o) => sum + orderTotal(o), 0)
  return (
    <div className="orders-side">
      <div className="orders-summary">
        <p>{plural(orders.length, 'order')} · {waiting} waiting approval</p>
        <p className="orders-summary-amount">{money(weekTotal)}</p>
        <p>Total this week</p>
        <ApproveAllButton orders={orders} approving={approving} onApproveAll={onApproveAll} className="btn orders-summary-approve" />
      </div>
      {orders.map((order) => {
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
              <StatusPill order={order} approving={approving} />
            </span>
            <span className="label">Delivery {order.delivery} · <strong>{money(orderTotal(order))}</strong></span>
          </button>
        )
      })}
    </div>
  )
}

// One supplier at a time: the first is shown by default, clicking another switches to it.
// Approving one order or all of them ticks them off in place (useApproving).
function BySupplier({ orders, onApprove, onApproveAll, actions, approving }: {
  orders: Order[]
  onApprove: (order: Order) => void
  onApproveAll: () => void
  actions: Actions
  approving: Approving
}) {
  const [selectedId, setSelectedId] = useState(orders[0].id)
  const selected = orders.find((o) => o.id === selectedId) ?? orders[0]
  return (
    <div className="orders-layout">
      <SupplierList orders={orders} selectedId={selected.id} onSelect={setSelectedId} onApproveAll={onApproveAll} approving={approving} />
      <SupplierOrder
        order={selected}
        onChangeQty={(ingredient, value) => actions.changeQty(selected.id, ingredient, value)}
        onReset={() => actions.reset(selected.id)}
        onApprove={() => onApprove(selected)}
      />
    </div>
  )
}

function ByIngredient({ orders, actions, onApproveAll, approving }: {
  orders: Order[]
  actions: Actions
  onApproveAll: () => void
  approving: Approving
}) {
  const rows = orders.flatMap((order) => order.lines.map((line) => ({ order, line })))
    .sort((a, b) => a.line.ingredient.localeCompare(b.line.ingredient))
  const belowMinimum = orders.filter((o) => shortBy(o) > 0)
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
                  <td><StatusPill order={order} approving={approving} /></td>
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
        <ApproveAllButton orders={orders} approving={approving} onApproveAll={onApproveAll} className="btn btn-primary" />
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

  const approving = useApproving(actions.approve)
  // Ticks these orders off one by one, in place.
  const approveOrders = (list: Order[]) => approving.start(list.filter((order) => !order.approved).map((order) => order.id))
  const approveAll = () => approveOrders(orders)

  return (
    <>
      <header className="orders-header">
        <p className="orders-kicker">Week of October 13</p>
        <h1>Recommended orders</h1>
        <p className="subtitle">Built from your 14-day forecast. You always approve before anything is sent.</p>
      </header>
      <Segmented label="Group orders" options={VIEWS} value={view} onChange={setView} />
      {view === VIEWS[0]
        ? <BySupplier orders={orders} actions={actions} approving={approving} onApprove={(order) => approveOrders([order])} onApproveAll={approveAll} />
        : <ByIngredient orders={orders} actions={actions} approving={approving} onApproveAll={approveAll} />}
      <p className="visually-hidden" role="status">
        {!approving.busy && approving.lastRun > 0 ? `${plural(approving.lastRun, 'order')} approved` : ''}
      </p>
    </>
  )
}
