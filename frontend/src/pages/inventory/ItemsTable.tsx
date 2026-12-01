// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { PencilSimple } from '@phosphor-icons/react'
import { FoodPicture } from '../../components/FoodPicture'
import { foodFor } from '../../lib/food'
import { formatPricePerUnit, formatQty, isIncomplete, plural } from '../../mocks/helpers'
import type { InventoryItem, Vendor } from '../../mocks/types'

// A value, or a gold "Add …" link that opens the item so the missing detail can be filled in.
function Value({ value, missing, onFix, num }: {
  value: string | null
  missing: string
  onFix: () => void
  num?: boolean
}) {
  return (
    <td className={num ? 'num' : undefined}>
      {value ?? <button type="button" className="vd-add" onClick={onFix}>{missing}</button>}
    </td>
  )
}

function rowClassFor(item: InventoryItem, incomplete: boolean): string | undefined {
  if (incomplete) return 'incomplete'
  return item.active ? undefined : 'inactive'
}

export function ItemsTable({ items, vendors, onEdit }: {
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
            <th>Pack</th>
            <th className="num">Price</th>
            <th>Order min</th>
            <th>Arrives in</th>
            <th><span className="visually-hidden">Actions</span></th>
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
                    <FoodPicture name={item.name} placeholder={food.picture} className={`vd-food ${food.kind}`} />
                    <strong>{item.name}</strong>
                    {incomplete && <span className="vd-pill warning">Missing details</span>}
                    {!item.active && <span className="vd-pill">Inactive</span>}
                  </span>
                </td>
                <Value value={vendor?.name ?? null} missing="Add vendor" onFix={fix} />
                <Value
                  value={item.packName && item.packSize !== null ? `${item.packName[0].toUpperCase()}${item.packName.slice(1)} · ${formatQty(item.packSize, item.stockUnit)}` : null}
                  missing="Add pack"
                  onFix={fix}
                />
                <Value value={formatPricePerUnit(item)?.replace(' / ', '/') ?? null} missing="Add price" onFix={fix} num />
                <Value value={item.orderMinPacks === null ? null : plural(item.orderMinPacks, item.packName ?? 'pack')} missing="Add minimum" onFix={fix} />
                <Value value={item.leadTimeDays === null ? null : plural(item.leadTimeDays, 'day')} missing="Add lead time" onFix={fix} />
                <td className="row-action">
                  {incomplete
                    ? <button type="button" className="btn btn-primary btn-sm" onClick={fix}>Complete</button>
                    : (
                      <button type="button" className="vd-edit" onClick={fix} aria-label={`Edit ${item.name}`} title="Edit">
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
