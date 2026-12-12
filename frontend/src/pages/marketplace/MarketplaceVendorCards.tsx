// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Marketplace vendors that deliver to the restaurant, before any search (issue #186).

import type { ReactNode } from 'react'
import { Badge } from '../../components/Badge'
import type { MarketplaceVendor } from '../../api/marketplace'
import { formatMinimum, formatWeekdays } from './format'

const SHOWN_PRODUCTS = 6

function productNames(vendor: MarketplaceVendor): string {
  const names = [...new Set(vendor.products.map((p) => p.ingredient_name))]
  const more = names.length - SHOWN_PRODUCTS
  return names.slice(0, SHOWN_PRODUCTS).join(', ') + (more > 0 ? ` and ${more} more` : '')
}

// action: what the card offers, e.g. the Add to my vendors button
export function MarketplaceVendorCards({
  vendors,
  action,
}: {
  vendors: MarketplaceVendor[]
  action?: (vendor: MarketplaceVendor) => ReactNode
}) {
  if (vendors.length === 0) {
    return <p className="list-empty card">No marketplace vendors deliver to your area yet.</p>
  }
  return (
    <div className="vendor-grid">
      {vendors.map((vendor) => (
        <article key={vendor.id} className="card vendor-card" aria-label={vendor.name}>
          <div className="vendor-head">
            <span className="avatar" aria-hidden="true">
              {vendor.name.charAt(0).toUpperCase()}
            </span>
            <div>
              <h3>{vendor.name}</h3>
              <div className="caption">
                {vendor.city}, {vendor.region}
              </div>
            </div>
          </div>
          {vendor.my_vendor_id && (
            <div>
              <Badge tone="success">In my vendors</Badge>
            </div>
          )}
          {vendor.description && <div className="caption">{vendor.description}</div>}
          <div className="vendor-terms">
            <div>Sells {productNames(vendor)}</div>
            <div className="caption">
              Delivers{' '}
              <strong className="secondary">{formatWeekdays(vendor.delivery_weekdays)}</strong>
            </div>
            <div className="caption">{formatMinimum(vendor.order_minimum_amount)}</div>
          </div>
          {action?.(vendor)}
        </article>
      ))}
    </div>
  )
}
