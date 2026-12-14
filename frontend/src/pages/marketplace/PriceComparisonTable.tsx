// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Side-by-side prices for one search (issue #186). Every price shows its source and date;
// prices older than 30 days are marked stale, and reference prices (e.g. USDA) are labelled
// so they are never mistaken for a vendor's quote.

import type { ReactNode } from 'react'
import { Badge } from '../../components/Badge'
import type { PriceComparison } from '../../api/marketplace'
import {
  cheapestQuoteIds,
  formatDate,
  formatMinimum,
  formatPackPrice,
  formatUnitPrice,
  formatWeekdays,
} from './format'

function VendorCell({ row }: { row: PriceComparison }) {
  if (row.vendor === null) {
    return (
      <td>
        <span className="item-name">
          <span className="strong">{row.market_name}</span>
          <Badge tone="neutral" icon="info">
            Reference price
          </Badge>
        </span>
      </td>
    )
  }
  return (
    <td>
      <span className="item-name">
        <span className="strong">{row.vendor.name}</span>
        {row.vendor.my_vendor_id && <Badge tone="success">In my vendors</Badge>}
      </span>
      <div className="caption">{row.vendor.city}</div>
    </td>
  )
}

// action: what a quote row offers, e.g. the Add to my vendors button
export function PriceComparisonTable({
  rows,
  action,
}: {
  rows: PriceComparison[] // already in the order to show
  action?: (row: PriceComparison) => ReactNode
}) {
  const cheapest = cheapestQuoteIds(rows)
  return (
    <div className="table-scroll">
      <table className="items-table comparison-table">
        <thead>
          <tr>
            <th>Vendor</th>
            <th>Product</th>
            <th className="num">Pack price</th>
            <th className="num">Price per unit</th>
            <th>Minimum order</th>
            <th>Delivers</th>
            <th>Price source</th>
            {action && (
              <th>
                <span className="visually-hidden">Actions</span>
              </th>
            )}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={`${row.type}-${row.id}`}
              className={row.type === 'reference' ? 'reference' : undefined}
            >
              <VendorCell row={row} />
              <td>
                <div>{row.product_name}</div>
                <div className="caption">{row.pack_description}</div>
              </td>
              <td className="num">{formatPackPrice(row)}</td>
              <td className="num">
                <span className="item-name unit-price">
                  {cheapest.has(row.id) && <Badge tone="success">Cheapest</Badge>}
                  <span className="strong">{formatUnitPrice(row)}</span>
                </span>
              </td>
              <td>{row.vendor ? formatMinimum(row.vendor.order_minimum_amount) : 'Not sold'}</td>
              <td>{row.vendor ? formatWeekdays(row.vendor.delivery_weekdays) : '—'}</td>
              <td>
                <div className="caption source">{row.source}</div>
                <span className="item-name">
                  <span className="caption">
                    {row.type === 'reference'
                      ? `Reported ${formatDate(row.price_updated_at, 'UTC')}`
                      : `Updated ${formatDate(row.price_updated_at)}`}
                  </span>
                  {row.is_stale && <Badge tone="warning">Stale</Badge>}
                </span>
              </td>
              {action && (
                <td className="row-action">{row.type === 'quote' ? action(row) : null}</td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
