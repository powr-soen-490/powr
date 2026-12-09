// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import { Plus } from '@phosphor-icons/react'
import { listPriceChanges, type PriceChange } from '../api/marketplace'
import { listVendors, needsDetails, type ApiVendor } from '../api/vendors'
import { SearchField, Select } from '../components/fields'
import { Segmented } from '../components/Segmented'
import { useToast } from '../components/Toast'
import { isIncomplete, plural } from '../mocks/helpers'
import { useMockData } from '../mocks/MockDataProvider'
import type { InventoryItem, Vendor, Weekday } from '../mocks/types'
import { ApiVendorDialog } from './inventory/ApiVendorDialog'
import { CsvImportDialog } from './inventory/CsvImportDialog'
import { filterItems, SORT_OPTIONS, type ItemSort } from './inventory/filterItems'
import { ItemDialog } from './inventory/ItemDialog'
import { ItemsTable } from './inventory/ItemsTable'
import { PriceChangesDialog } from './inventory/PriceChangesDialog'
import { VendorDialog } from './inventory/VendorDialog'
import { VendorsSection } from './inventory/VendorsSection'
import { VendorSummary } from './inventory/VendorSummary'
import { formatMinimum } from './marketplace/format'
import { Marketplace } from './marketplace/Marketplace'
import './Inventory.css'
import { LoadingRegion, SkeletonCard } from '../components/Skeleton'

const TABS = ['My vendors', 'Marketplace']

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
    notes: [
      // "$1,500.00 minimum", written like on the marketplace cards
      v.order_minimum_amount !== null && formatMinimum(v.order_minimum_amount),
      v.order_cutoff_time && `Cutoff ${v.order_cutoff_time}`,
    ]
      .filter(Boolean)
      .join(' · '),
    fromMarketplace: v.source === 'marketplace',
    needsDetails: needsDetails(v),
  }
}

// onOpenRestaurantDetails: opens Settings > Restaurant details, where the marketplace's address
// is entered.
export function Inventory({
  onOpenRestaurantDetails,
}: { onOpenRestaurantDetails?: () => void } = {}) {
  const { items, vendors, saveItem, saveVendor } = useMockData()
  const { showToast } = useToast()
  const [tab, setTab] = useState(TABS[0])
  // Vendors saved on the server; the mockup's sample vendors are shown while there are none
  const [savedVendors, setSavedVendors] = useState<ApiVendor[] | null>(null)
  // False until the first answer about the saved vendors, so the vendor cards show skeletons.
  const [vendorsLoaded, setVendorsLoaded] = useState(false)
  const [editingSaved, setEditingSaved] = useState<ApiVendor | null>(null)
  // Marketplace price changes of copied items, and the vendor whose changes are being reviewed
  const [priceChanges, setPriceChanges] = useState<PriceChange[]>([])
  const [reviewing, setReviewing] = useState<Vendor | null>(null)
  const [query, setQuery] = useState('')
  const [vendorId, setVendorId] = useState('all')
  const [sort, setSort] = useState<ItemSort>('name')
  const [incompleteOnly, setIncompleteOnly] = useState(false)
  const [editingItem, setEditingItem] = useState<InventoryItem | null>(null)
  // undefined = closed, null = adding a new vendor
  const [editingVendor, setEditingVendor] = useState<Vendor | null | undefined>(undefined)
  const [importingVendor, setImportingVendor] = useState<Vendor | null>(null)

  // Loaded again each time My vendors is shown, so vendors added on the Marketplace tab appear
  const [reload, setReload] = useState(0)
  useEffect(() => {
    if (tab !== TABS[0]) return
    let cancelled = false
    listVendors()
      .then((rows) => {
        if (!cancelled && rows.length > 0) setSavedVendors(rows)
      })
      .catch(() => {
        // Fallback to mock vendors when unauthenticated (e.g. /mockup).
      })
      .finally(() => {
        if (!cancelled) setVendorsLoaded(true)
      })
    listPriceChanges()
      .then((changes) => {
        if (!cancelled) setPriceChanges(changes)
      })
      .catch(() => {
        // Without them the cards simply show no price changes.
      })
    return () => {
      cancelled = true
    }
  }, [tab, reload])

  const changeCounts: Record<string, number> = {}
  for (const change of priceChanges) {
    changeCounts[change.vendor_id] = (changeCounts[change.vendor_id] ?? 0) + 1
  }
  const reviewingChanges = reviewing ? priceChanges.filter((c) => c.vendor_id === reviewing.id) : []

  const displayVendors = savedVendors ? savedVendors.map(toUiVendor) : vendors

  function editVendor(vendor: Vendor) {
    const saved = savedVendors?.find((v) => v.id === vendor.id)
    if (saved) setEditingSaved(saved)
    else setEditingVendor(vendor)
  }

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
          <p className="vd-kicker">
            {plural(items.length, 'ingredient')} · {plural(displayVendors.length, 'vendor')}
          </p>
          <h1>Vendors</h1>
          <p className="subtitle">
            How you buy each ingredient, what it costs, and how long it takes to arrive.
          </p>
        </div>
        <button type="button" className="btn btn-primary" onClick={() => setEditingVendor(null)}>
          <Plus size={18} aria-hidden="true" /> Add vendor
        </button>
      </header>

      <div className="vendor-tabs">
        <Segmented label="Vendors view" options={TABS} value={tab} onChange={setTab} />
      </div>

      {tab === 'Marketplace' ? (
        <Marketplace onOpenRestaurantDetails={onOpenRestaurantDetails} />
      ) : (
        <>
          <VendorSummary
            items={items}
            vendors={displayVendors}
            incompleteOnly={showIncomplete}
            onToggleIncomplete={() => setIncompleteOnly(!showIncomplete)}
          />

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
              <ItemsTable items={shown} vendors={vendors} onEdit={setEditingItem} />
            )}
          </section>

          {!vendorsLoaded ? (
            <LoadingRegion label="Loading your vendors…" className="skeleton-grid">
              <SkeletonCard lines={3} />
              <SkeletonCard lines={3} />
              <SkeletonCard lines={3} />
            </LoadingRegion>
          ) : (
            <VendorsSection
              vendors={displayVendors}
              items={items}
              onEdit={editVendor}
              priceChangeCounts={changeCounts}
              onReviewPrices={setReviewing}
              onImportCsv={setImportingVendor}
            />
          )}
        </>
      )}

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
      {editingSaved && (
        <ApiVendorDialog
          vendor={editingSaved}
          onClose={() => setEditingSaved(null)}
          onSaved={(vendor) => {
            setEditingSaved(null)
            setReload((n) => n + 1)
            showToast(`${vendor.name} saved`)
          }}
        />
      )}
      {reviewing && reviewingChanges.length > 0 && (
        <PriceChangesDialog
          vendorName={reviewing.name}
          changes={reviewingChanges}
          onClose={() => setReviewing(null)}
          onReviewed={(message, allReviewed) => {
            if (allReviewed) setReviewing(null)
            setReload((n) => n + 1)
            showToast(message)
          }}
        />
      )}
      {importingVendor && (
        <CsvImportDialog
          vendor={importingVendor}
          onClose={() => setImportingVendor(null)}
          onImported={(count) =>
            showToast(`Imported ${count} vendor item${count === 1 ? '' : 's'}`)
          }
        />
      )}
    </>
  )
}
