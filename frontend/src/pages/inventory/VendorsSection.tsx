// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { Badge } from '../../components/Badge'
import { Button } from '../../components/Button'
import { SearchField } from '../../components/fields'
import { plural } from '../../mocks/helpers'
import type { InventoryItem, Vendor } from '../../mocks/types'

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

export function VendorsSection({
  vendors, items, onAdd, onEdit, onImportCsv, priceChangeCounts = {}, onReviewPrices,
}: {
  vendors: Vendor[]
  items: InventoryItem[]
  onAdd: () => void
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
    <section className="vendors" aria-labelledby="vendors-title">
      <h2 id="vendors-title">Suppliers</h2>
      <div className="vendor-toolbar">
        <SearchField className="vendor-search" label="Search vendors" hideLabel placeholder="Search vendors" value={query} onChange={setQuery} />
        <Button variant="primary" icon="plus" onClick={onAdd}>Add vendor</Button>
      </div>
      {shown.length === 0 ? (
        <p className="list-empty card">No vendors match your search.</p>
      ) : (
        <div className="vendor-grid">
          {shown.map((v) => {
            const supplied = items.filter((i) => i.active && i.vendorId === v.id).length
            const contact = [v.phone, v.email].filter(Boolean).join(' · ')
            return (
              <article key={v.id} className="card vendor-card">
                <div className="vendor-head">
                  <span className="avatar" aria-hidden="true">{v.name.charAt(0).toUpperCase()}</span>
                  <h3>{v.name}</h3>
                </div>
                {(v.fromMarketplace || v.needsDetails) && (
                  <div className="field-row">
                    {v.fromMarketplace && <Badge tone="info" icon="info">Marketplace</Badge>}
                    {v.needsDetails && <Badge tone="warning">Needs details</Badge>}
                  </div>
                )}
                {v.needsDetails && (
                  <div className="caption">Add the order minimum and cutoff time before ordering.</div>
                )}
                {(priceChangeCounts[v.id] ?? 0) > 0 && (
                  <div className="price-change-note">
                    <Badge tone="info" icon="info">
                      {plural(priceChangeCounts[v.id], 'price')} changed in the marketplace
                    </Badge>
                    {onReviewPrices && (
                      <Button size="sm" onClick={() => onReviewPrices(v)}
                        aria-label={`Review price changes for ${v.name}`}>
                        Review
                      </Button>
                    )}
                  </div>
                )}
                <div className="vendor-details">
                  {contact && <div className="caption">{contact}</div>}
                  {v.location && <div className="caption">{v.location}</div>}
                </div>
                <div className="vendor-terms">
                  <div>Supplies {plural(supplied, 'item')}</div>
                  <div className="caption">Next order by: <strong className="secondary">{v.orderByDay ?? 'Not set'}</strong></div>
                  {v.notes && <div className="caption">{v.notes}</div>}
                </div>
                <div className="field-row">
                  <Button size="sm" icon="pencil" className="vendor-edit" onClick={() => onEdit(v)}>Edit</Button>
                  {UUID_RE.test(v.id) && (
                    <Button size="sm" onClick={() => onImportCsv(v)}>Import CSV</Button>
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
