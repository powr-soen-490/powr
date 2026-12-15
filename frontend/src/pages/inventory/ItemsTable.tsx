// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { PencilSimple } from '@phosphor-icons/react'
import { FoodPicture } from '../../components/FoodPicture'
import { foodFor } from '../../lib/food'
import { formatPricePerUnit, formatQty, isIncomplete, plural } from '../../mocks/helpers'
import type { InventoryItem, Vendor } from '../../mocks/types'

// A value, or a gold "Add …" link that opens the item so the missing detail can be filled in.
function Value({
  value,
  missing,
  onFix,
  num,
  phoneHide,
}: {
  value: string | null
  missing: string
  onFix: () => void
  num?: boolean
  phoneHide?: boolean // left out on a phone, where the table keeps item, vendor and price
}) {
  const classes = [num && 'num', phoneHide && 'phone-hide'].filter(Boolean).join(' ')
  return (
    <td className={classes || undefined}>
      {value ?? (
        <button type="button" className="vd-add" onClick={onFix}>
          {missing}
        </button>
      )}
    </td>
  )
}

function rowClassFor(item: InventoryItem, incomplete: boolean): string | undefined {
  if (incomplete) return 'incomplete'
  return item.active ? undefined : 'inactive'
}

export function ItemsTable({
  items,
  vendors,
  onEdit,
}: {
  items: InventoryItem[]
  vendors: Vendor[]
  onEdit: (item: InventoryItem) => void
}) {
  return (
    <div className="table-scroll">
      <table className="vd-table">
        <thead>
          <tr>
            <th>Item</th>
            <th>Vendor</th>
            <th className="phone-hide">Pack</th>
            <th className="num">Price</th>
            <th className="phone-hide">Order min</th>
            <th className="phone-hide">Arrives in</th>
            <th>
              <span className="visually-hidden">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => {
            const incomplete = isIncomplete(item)
            const vendor = vendors.find((v) => v.id === item.vendorId)
            const food = foodFor(item.name)
            const fix = () => onEdit(item)
            const rowClass = rowClassFor(item, incomplete)
            return (
              <tr key={item.id} className={rowClass}>
                <td>
                  <span className="vd-item">
                    <FoodPicture name={item.name} className={`vd-food ${food.kind}`} />
                    <strong>{item.name}</strong>
                    {incomplete && <span className="vd-pill warning">Missing details</span>}
                    {!item.active && <span className="vd-pill">Inactive</span>}
                  </span>
                </td>
                <Value value={vendor?.name ?? null} missing="Add vendor" onFix={fix} />
                <Value
                  value={
                    item.packName && item.packSize !== null
                      ? `${item.packName[0].toUpperCase()}${item.packName.slice(1)} · ${formatQty(item.packSize, item.stockUnit)}`
                      : null
                  }
                  missing="Add pack"
                  onFix={fix}
                  phoneHide
                />
                <Value
                  value={formatPricePerUnit(item)?.replace(' / ', '/') ?? null}
                  missing="Add price"
                  onFix={fix}
                  num
                />
                <Value
                  value={
                    item.orderMinPacks === null
                      ? null
                      : plural(item.orderMinPacks, item.packName ?? 'pack')
                  }
                  missing="Add minimum"
                  onFix={fix}
                  phoneHide
                />
                <Value
                  value={item.leadTimeDays === null ? null : plural(item.leadTimeDays, 'day')}
                  missing="Add lead time"
                  onFix={fix}
                  phoneHide
                />
                <td className="row-action">
                  {incomplete ? (
                    // Only the pencil on a phone, where the row is narrow.
                    <button
                      type="button"
                      className="btn btn-primary btn-sm vd-complete"
                      onClick={fix}
                      aria-label={`Complete ${item.name}`}
                    >
                      <PencilSimple size={16} aria-hidden="true" className="vd-complete-icon" />
                      <span className="phone-hide">Complete</span>
                    </button>
                  ) : (
                    <button
                      type="button"
                      className="vd-edit"
                      onClick={fix}
                      aria-label={`Edit ${item.name}`}
                      title="Edit"
                    >
                      <PencilSimple size={18} aria-hidden="true" />
                    </button>
                  )}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
