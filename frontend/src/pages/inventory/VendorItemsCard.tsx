// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { SearchField, Select } from '../../components/fields'
import type { InventoryItem, Vendor } from '../../mocks/types'
import { filterItems, SORT_OPTIONS, type ItemSort } from './filterItems'
import { ItemsTable } from './ItemsTable'

type Props = {
  items: InventoryItem[]
  vendors: Vendor[]
  // Set from the vendor summary; Clear filters turns it off with the others.
  incompleteOnly: boolean
  onClearIncomplete: () => void
  onEdit: (item: InventoryItem) => void
}

// Every vendor item, with search, a vendor filter and a sort.
export function VendorItemsCard({
  items,
  vendors,
  incompleteOnly,
  onClearIncomplete,
  onEdit,
}: Props) {
  const [query, setQuery] = useState('')
  const [vendorId, setVendorId] = useState('all')
  const [sort, setSort] = useState<ItemSort>('name')
  const shown = filterItems(items, { query, vendorId, sort, incompleteOnly })

  function clearFilters() {
    setQuery('')
    setVendorId('all')
    onClearIncomplete()
  }

  return (
    <section className="card flush vd-items" aria-label="Vendor items">
      <div className="filter-bar">
        <SearchField
          className="w-320"
          label="Search items"
          placeholder="e.g. feta"
          value={query}
          onChange={setQuery}
        />
        <Select
          className="w-200"
          label="Vendor"
          value={vendorId}
          options={[
            { value: 'all', label: 'All vendors' },
            ...vendors.map((v) => ({ value: v.id, label: v.name })),
          ]}
          onChange={setVendorId}
        />
        <Select
          className="w-200"
          label="Sort by"
          value={sort}
          options={SORT_OPTIONS}
          onChange={(s) => setSort(s as ItemSort)}
        />
      </div>
      {shown.length === 0 ? (
        <p className="list-empty">
          No items match your filters.{' '}
          <button type="button" className="link" onClick={clearFilters}>
            Clear filters
          </button>
        </p>
      ) : (
        <ItemsTable items={shown} vendors={vendors} onEdit={onEdit} />
      )}
    </section>
  )
}
