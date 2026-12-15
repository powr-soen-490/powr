// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { isIncomplete } from '../../mocks/helpers'
import type { InventoryItem } from '../../mocks/types'

export type ItemSort = 'name' | 'lead'

export const SORT_OPTIONS: { value: ItemSort; label: string }[] = [
  { value: 'name', label: 'Name A–Z' },
  { value: 'lead', label: 'Lead time' },
]

// Missing values sort last whichever direction the column runs.
const COMPARE: Record<ItemSort, (a: InventoryItem, b: InventoryItem) => number> = {
  name: (a, b) => a.name.localeCompare(b.name),
  lead: (a, b) => (a.leadTimeDays ?? Infinity) - (b.leadTimeDays ?? Infinity),
}

export function filterItems(
  items: InventoryItem[],
  opts: {
    query: string
    vendorId: string
    sort: ItemSort
    incompleteOnly: boolean
  },
): InventoryItem[] {
  const q = opts.query.trim().toLowerCase()
  return items
    .filter((i) => i.name.toLowerCase().includes(q))
    .filter((i) => opts.vendorId === 'all' || i.vendorId === opts.vendorId)
    .filter((i) => !opts.incompleteOnly || isIncomplete(i))
    .sort(COMPARE[opts.sort])
}
