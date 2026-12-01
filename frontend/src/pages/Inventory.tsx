// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import { listVendors, type ApiVendor } from '../api/vendors'
import { Plus } from '@phosphor-icons/react'
import { SearchField, Select } from '../components/fields'
import { useToast } from '../components/Toast'
import { isIncomplete, plural } from '../mocks/helpers'
import { useMockData } from '../mocks/MockDataProvider'
import type { InventoryItem, Vendor, Weekday } from '../mocks/types'
import { CsvImportDialog } from './inventory/CsvImportDialog'
import { filterItems, SORT_OPTIONS, type ItemSort } from './inventory/filterItems'
import { ItemDialog } from './inventory/ItemDialog'
import { ItemsTable } from './inventory/ItemsTable'
import { VendorDialog } from './inventory/VendorDialog'
import { VendorsSection } from './inventory/VendorsSection'
import { VendorSummary } from './inventory/VendorSummary'
import './Inventory.css'

const WEEKDAYS: Weekday[] = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
]

function toUiVendor(v: ApiVendor): Vendor {
  const firstDay = v.delivery_weekdays[0]
  return {
    id: v.id,
    name: v.name,
    phone: v.contact_phone ?? '',
    email: v.contact_email ?? '',
    location: '',
    orderByDay: firstDay !== undefined ? (WEEKDAYS[firstDay] ?? null) : null,
    notes: v.order_cutoff_time ? `Cutoff ${v.order_cutoff_time}` : '',
  }
}

export function Inventory() {
  const { items, vendors, saveItem, saveVendor } = useMockData()
  const { showToast } = useToast()
  const [apiVendors, setApiVendors] = useState<Vendor[] | null>(null)
  const [query, setQuery] = useState('')
  const [vendorId, setVendorId] = useState('all')
  const [sort, setSort] = useState<ItemSort>('name')
  const [incompleteOnly, setIncompleteOnly] = useState(false)
  const [editingItem, setEditingItem] = useState<InventoryItem | null>(null)
  // undefined = closed, null = adding a new vendor
  const [editingVendor, setEditingVendor] = useState<Vendor | null | undefined>(undefined)
  const [importingVendor, setImportingVendor] = useState<Vendor | null>(null)

  useEffect(() => {
    let cancelled = false
    listVendors()
      .then((rows) => {
        if (!cancelled && rows.length > 0) setApiVendors(rows.map(toUiVendor))
      })
      .catch(() => {
        // Fallback to mock vendors when unauthenticated (e.g. /mockup).
      })
    return () => {
      cancelled = true
    }
  }, [])

  const displayVendors = apiVendors ?? vendors

  const incomplete = items.filter(isIncomplete).length
  // Once nothing is incomplete the filter would only show an empty table.
  const showIncomplete = incompleteOnly && incomplete > 0
  const shown = filterItems(items, { query, vendorId, sort, incompleteOnly: showIncomplete })

  function clearFilters() {
    setQuery('')
    setVendorId('all')
    setIncompleteOnly(false)
  }

  return (
    <>
      <header className="vd-header">
        <div>
          <p className="vd-kicker">{plural(items.length, 'ingredient')} · {plural(displayVendors.length, 'vendor')}</p>
          <h1>Vendors</h1>
          <p className="subtitle">How you buy each ingredient, what it costs, and how long it takes to arrive.</p>
        </div>
        <button type="button" className="btn btn-primary" onClick={() => setEditingVendor(null)}>
          <Plus size={18} aria-hidden="true" /> Add vendor
        </button>
      </header>

      <VendorSummary
        items={items}
        vendors={displayVendors}
        incompleteOnly={showIncomplete}
        onToggleIncomplete={() => setIncompleteOnly(!showIncomplete)}
      />

      <section className="card flush vd-items" aria-label="Vendor items">
        <div className="filter-bar">
          <SearchField className="w-320" label="Search items" placeholder="e.g. feta" value={query} onChange={setQuery} />
          <Select
            className="w-200"
            label="Vendor"
            value={vendorId}
            options={[{ value: 'all', label: 'All vendors' }, ...vendors.map((v) => ({ value: v.id, label: v.name }))]}
            onChange={setVendorId}
          />
          <Select className="w-200" label="Sort by" value={sort} options={SORT_OPTIONS} onChange={(s) => setSort(s as ItemSort)} />
        </div>
        {shown.length === 0 ? (
          <p className="list-empty">
            No items match your filters. <button type="button" className="link" onClick={clearFilters}>Clear filters</button>
          </p>
        ) : (
          <ItemsTable items={shown} vendors={vendors} onEdit={setEditingItem} />
        )}
      </section>

      <VendorsSection
        vendors={displayVendors}
        items={items}
        onEdit={setEditingVendor}
        onImportCsv={setImportingVendor}
      />

      {editingItem && (
        <ItemDialog
          item={editingItem}
          vendors={vendors}
          onClose={() => setEditingItem(null)}
          onSave={(item) => {
            saveItem(item)
            setEditingItem(null)
            showToast(`${item.name} saved`)
          }}
        />
      )}
      {editingVendor !== undefined && (
        <VendorDialog
          vendor={editingVendor}
          onClose={() => setEditingVendor(undefined)}
          onSave={(vendor) => {
            saveVendor(vendor)
            setEditingVendor(undefined)
            showToast(`${vendor.name} saved`)
          }}
        />
      )}
      {importingVendor && (
        <CsvImportDialog
          vendor={importingVendor}
          onClose={() => setImportingVendor(null)}
          onImported={(count) => showToast(`Imported ${count} vendor item${count === 1 ? '' : 's'}`)}
        />
      )}
    </>
  )
}
