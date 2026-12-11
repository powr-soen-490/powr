// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { PencilSimple, Truck, UploadSimple } from '@phosphor-icons/react'
import { Badge } from '../../components/Badge'
import { SearchField } from '../../components/fields'
import { plural } from '../../mocks/helpers'
import type { InventoryItem, Vendor } from '../../mocks/types'

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

// "Arrives in 2 days · 6 items": the shortest lead time among the items this vendor supplies.
function summary(vendor: Vendor, items: InventoryItem[]): string {
  const supplied = items.filter((i) => i.active && i.vendorId === vendor.id)
  const leads = supplied.map((i) => i.leadTimeDays).filter((d): d is number => d !== null)
  const parts = [
    leads.length > 0 ? `Arrives in ${plural(Math.min(...leads), 'day')}` : null,
    plural(supplied.length, 'item'),
  ]
  return parts.filter(Boolean).join(' · ')
}

export function VendorsSection({
  vendors,
  items,
  onEdit,
  onImportCsv,
  priceChangeCounts = {},
  onReviewPrices,
}: {
  vendors: Vendor[]
  items: InventoryItem[]
  onEdit: (vendor: Vendor) => void
  onImportCsv: (vendor: Vendor) => void
  // How many of each vendor's items changed price in the marketplace (issue #186)
  priceChangeCounts?: Record<string, number>
  onReviewPrices?: (vendor: Vendor) => void
}) {
  const [query, setQuery] = useState('')
  const q = query.trim().toLowerCase()
  const shown = vendors.filter((v) => v.name.toLowerCase().includes(q))

  return (
    <section className="vd-vendors" aria-labelledby="vendors-title">
      <div className="vd-vendors-head">
        <h2 id="vendors-title">Vendors</h2>
        <SearchField
          className="vd-vendor-search"
          label="Search vendors"
          hideLabel
          placeholder="Search vendors"
          value={query}
          onChange={setQuery}
        />
      </div>
      {shown.length === 0 ? (
        <p className="list-empty card">No vendors match your search.</p>
      ) : (
        <div className="vd-vendor-grid">
          {shown.map((v) => {
            const contact = [v.phone, v.email].filter(Boolean).join(' · ')
            return (
              <article key={v.id} className="card vd-vendor">
                <div className="vd-vendor-name">
                  <span className="vd-vendor-icon" aria-hidden="true">
                    <Truck size={20} weight="duotone" />
                  </span>
                  <h3>{v.name}</h3>
                </div>
                {(v.fromMarketplace || v.needsDetails) && (
                  <div className="field-row">
                    {v.fromMarketplace && (
                      <Badge tone="info" icon="info">
                        Marketplace
                      </Badge>
                    )}
                    {v.needsDetails && <Badge tone="warning">Needs details</Badge>}
                  </div>
                )}
                {v.needsDetails && (
                  <div className="caption">
                    Add the order minimum and cutoff time before ordering.
                  </div>
                )}
                {(priceChangeCounts[v.id] ?? 0) > 0 && (
                  <div className="price-change-note">
                    <Badge tone="info" icon="info">
                      {plural(priceChangeCounts[v.id], 'price')} changed in the marketplace
                    </Badge>
                    {onReviewPrices && (
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => onReviewPrices(v)}
                        aria-label={`Review price changes for ${v.name}`}
                      >
                        Review
                      </button>
                    )}
                  </div>
                )}
                <p className="vd-vendor-line">{summary(v, items)}</p>
                <div className="vd-vendor-details label">
                  {contact && <span>{contact}</span>}
                  {v.location && <span>{v.location}</span>}
                  <span>
                    Order by <strong>{v.orderByDay ?? 'not set'}</strong>
                    {v.notes ? ` · ${v.notes}` : ''}
                  </span>
                </div>
                <div className="vd-vendor-actions">
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => onEdit(v)}
                  >
                    <PencilSimple size={16} aria-hidden="true" /> Edit
                  </button>
                  {UUID_RE.test(v.id) && (
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => onImportCsv(v)}
                    >
                      <UploadSimple size={16} aria-hidden="true" /> Import CSV
                    </button>
                  )}
                </div>
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}
