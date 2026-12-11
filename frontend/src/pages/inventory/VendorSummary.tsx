// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { CalendarCheck, CheckCircle, Package, PencilSimpleLine } from '@phosphor-icons/react'
import { isIncomplete, plural } from '../../mocks/helpers'
import type { InventoryItem, Vendor, Weekday } from '../../mocks/types'

const WEEK: Weekday[] = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
]

// The earliest order day in the week and who it is for, e.g. Monday: Costco.
function nextOrderDay(vendors: Vendor[]): { day: Weekday; vendors: string[] } | null {
  const scheduled = vendors.filter((v) => v.orderByDay !== null)
  if (scheduled.length === 0) return null
  const day = WEEK.find((d) => scheduled.some((v) => v.orderByDay === d)) as Weekday
  return { day, vendors: scheduled.filter((v) => v.orderByDay === day).map((v) => v.name) }
}

// Three cards above the table: what blocks ordering, when the next order is due, how ready the list is.
export function VendorSummary({
  items,
  vendors,
  incompleteOnly,
  onToggleIncomplete,
}: {
  items: InventoryItem[]
  vendors: Vendor[]
  incompleteOnly: boolean
  onToggleIncomplete: () => void
}) {
  const active = items.filter((i) => i.active)
  const incomplete = active.filter(isIncomplete)
  const ready = active.length - incomplete.length
  const next = nextOrderDay(vendors)

  return (
    <div className="vd-summary">
      {incomplete.length > 0 ? (
        <button
          type="button"
          className="vd-summary-card warning"
          aria-pressed={incompleteOnly}
          onClick={onToggleIncomplete}
        >
          <span className="vd-summary-icon">
            <PencilSimpleLine size={22} weight="duotone" aria-hidden="true" />
          </span>
          <span>
            <strong>{plural(incomplete.length, 'item')} missing details</strong>
            <span>
              {incompleteOnly
                ? 'Showing only these · click to show all'
                : "We can't suggest orders for them yet"}
            </span>
          </span>
        </button>
      ) : (
        <div className="vd-summary-card ok">
          <span className="vd-summary-icon">
            <CheckCircle size={22} weight="duotone" aria-hidden="true" />
          </span>
          <span>
            <strong>Every item is ready</strong>
            <span>All have a vendor, pack, price and lead time</span>
          </span>
        </div>
      )}

      <div className="vd-summary-card info">
        <span className="vd-summary-icon">
          <CalendarCheck size={22} weight="duotone" aria-hidden="true" />
        </span>
        <span>
          <strong>{next ? `Next order due ${next.day}` : 'No order days set'}</strong>
          <span>{next ? next.vendors.join(', ') : 'Add an order day to each vendor'}</span>
        </span>
      </div>

      <div className="vd-summary-card dark">
        <span className="vd-summary-row">
          <span className="vd-summary-icon">
            <Package size={22} weight="duotone" aria-hidden="true" />
          </span>
          <span className="vd-summary-text">
            <strong>
              {ready} of {plural(active.length, 'item')} ready to order
            </strong>
            <span>{plural(vendors.length, 'vendor')}</span>
          </span>
        </span>
        <span
          className="vd-progress"
          role="img"
          aria-label={`${ready} of ${active.length} items ready`}
        >
          <span style={{ width: `${active.length ? (ready / active.length) * 100 : 0}%` }} />
        </span>
      </div>
    </div>
  )
}
