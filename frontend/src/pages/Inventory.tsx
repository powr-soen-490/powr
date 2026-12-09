// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { Plus } from '@phosphor-icons/react'
import { needsDetails, type ApiVendor } from '../api/vendors'
import { Segmented } from '../components/Segmented'
import { useToast } from '../components/Toast'
import { isIncomplete, plural } from '../mocks/helpers'
import { useMockData } from '../mocks/MockDataProvider'
import type { InventoryItem, Vendor, Weekday } from '../mocks/types'
import { ApiVendorDialog } from './inventory/ApiVendorDialog'
import { CsvImportDialog } from './inventory/CsvImportDialog'
import { ItemDialog } from './inventory/ItemDialog'
import { PriceChangesDialog } from './inventory/PriceChangesDialog'
import { useSavedVendors } from './inventory/useSavedVendors'
import { VendorItemsCard } from './inventory/VendorItemsCard'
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
  const { savedVendors, vendorsLoaded, priceChanges, reload } = useSavedVendors(tab === TABS[0])
  const [editingSaved, setEditingSaved] = useState<ApiVendor | null>(null)
  // The vendor whose marketplace price changes are being reviewed
  const [reviewing, setReviewing] = useState<Vendor | null>(null)
  const [incompleteOnly, setIncompleteOnly] = useState(false)
  const [editingItem, setEditingItem] = useState<InventoryItem | null>(null)
  // undefined = closed, null = adding a new vendor
  const [editingVendor, setEditingVendor] = useState<Vendor | null | undefined>(undefined)
  const [importingVendor, setImportingVendor] = useState<Vendor | null>(null)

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

          <VendorItemsCard
            items={items}
            vendors={vendors}
            incompleteOnly={showIncomplete}
            onClearIncomplete={() => setIncompleteOnly(false)}
            onEdit={setEditingItem}
          />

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
            reload()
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
            reload()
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
