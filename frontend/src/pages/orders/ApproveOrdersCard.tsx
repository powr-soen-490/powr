// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useRef, useState } from 'react'
import { motion } from 'motion/react'
import { CircleNotch, ClipboardText } from '@phosphor-icons/react'
import { DrawnCheck } from '../../components/DrawnCheck'
import { prefersReducedMotion } from '../../lib/motion'
import { money, plural } from './orders'

// After the card is open: how long each order is "checking", the pause before the result,
// and how long the result stays before the card closes by itself.
const CHECK_MS = 650
const SETTLE_MS = 250
const HOLD_MS = 2600

export type ApprovingOrder = { id: string; vendor: string; total: number; delivery: string }

interface ApproveOrdersCardProps {
  orders: ApprovingOrder[]
  // Called as each order is ticked off, so the table behind updates at the same time.
  onApproved: (orderId: string) => void
  // Called when the card closes (by itself, with Done, or with Esc).
  onClose: () => void
}

// Counts from the last shown value to the new one, so the total climbs as orders are ticked off.
function useCountTo(target: number): number {
  const reduce = prefersReducedMotion()
  const [shown, setShown] = useState(0)
  const from = useRef(0)
  useEffect(() => {
    if (reduce) return
    const start = performance.now()
    const begin = from.current
    let frame = 0
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / 450)
      const value = begin + (target - begin) * (1 - (1 - progress) ** 3)
      from.current = value
      setShown(value)
      if (progress < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [target, reduce])
  return reduce ? target : shown
}

// Played on "Approve all orders": a receipt-like card pops up over the page and ticks off each
// supplier's order one after the other, while the total counts up; the table behind updates as
// each one is approved. With "reduce motion" the card only fades and the ticks appear in place.
// Render it inside <AnimatePresence> so it fades out when closed.
export function ApproveOrdersCard({ orders, onApproved, onClose }: ApproveOrdersCardProps) {
  const [open, setOpen] = useState(false)
  const [checked, setChecked] = useState(0)
  const [finished, setFinished] = useState(false)
  const callbacks = useRef({ onApproved, onClose })
  const done = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    callbacks.current = { onApproved, onClose }
  })

  useEffect(() => {
    if (!open) return
    if (checked < orders.length) {
      const timer = setTimeout(() => {
        callbacks.current.onApproved(orders[checked].id)
        setChecked(checked + 1)
      }, CHECK_MS)
      return () => clearTimeout(timer)
    }
    const timer = finished
      ? setTimeout(() => callbacks.current.onClose(), HOLD_MS)
      : setTimeout(() => setFinished(true), SETTLE_MS)
    return () => clearTimeout(timer)
  }, [open, checked, finished, orders])

  useEffect(() => {
    if (finished) done.current?.focus()
  }, [finished])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && finished && callbacks.current.onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [finished])

  const approvedTotal = orders.slice(0, checked).reduce((sum, order) => sum + order.total, 0)
  const total = useCountTo(approvedTotal)
  const title = finished ? `${plural(orders.length, 'order')} approved` : 'Approving your orders…'
  return (
    <motion.div
      className="approve-scrim"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0, transition: { duration: 0.2 } }}
      transition={{ duration: 0.2 }}
    >
      <motion.div
        className="approve-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="approve-card-title"
        initial={{ opacity: 0, y: 28, scale: 0.94 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        exit={{ opacity: 0, y: 12, scale: 0.97 }}
        transition={{ type: 'spring', stiffness: 360, damping: 28 }}
        onAnimationComplete={() => setOpen(true)}
      >
        <header className="approve-card-head">
          <span className={`approve-card-icon${finished ? ' done' : ''}`}><ClipboardText size={24} weight="duotone" /></span>
          <div>
            <h2 id="approve-card-title" aria-live="polite">{title}</h2>
            <p className="label">{finished ? 'Locked and ready for your suppliers' : 'Checking each supplier'}</p>
          </div>
        </header>

        <ul className="approve-card-list">
          {orders.map((order, index) => {
            const state = index < checked ? 'done' : index === checked && open && !finished ? 'checking' : 'waiting'
            return (
              <motion.li
                key={order.id}
                className={`approve-card-row ${state}`}
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.15 + index * 0.07, duration: 0.25 }}
              >
                <span className="approve-card-state" aria-hidden="true">
                  {state === 'done' && <DrawnCheck />}
                  {state === 'checking' && <CircleNotch size={22} weight="bold" className="approve-card-spin" />}
                  {state === 'waiting' && <span className="approve-card-dot" />}
                </span>
                <span className="approve-card-vendor">
                  <strong>{order.vendor}</strong>
                  <span className="label">Delivery {order.delivery}</span>
                </span>
                <span className="approve-card-amount">{money(order.total)}</span>
                <span className="visually-hidden">{state === 'done' ? 'approved' : state === 'checking' ? 'checking' : 'waiting'}</span>
              </motion.li>
            )
          })}
        </ul>

        <div className="approve-card-total">
          <span>Total approved</span>
          <strong>{money(total >= approvedTotal ? approvedTotal : Math.round(total))}</strong>
        </div>

        <div className="approve-card-foot">
          <button ref={done} type="button" className="btn btn-primary" onClick={onClose} disabled={!finished}>
            Done
          </button>
        </div>
      </motion.div>
    </motion.div>
  )
}
