// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Reviews the marketplace price changes of one vendor's items (issue #186). Update takes the
// marketplace pack and price; Dismiss keeps Marco's own price. Either way the change goes away
// until the marketplace price or pack changes again. Nothing changes without Marco choosing it.
// Packs can differ, so each price also shows per kg, L or each.

import { useState } from 'react'
import { Button } from '../../components/Button'
import { Dialog } from '../../components/Dialog'
import {
  dismissPriceChanges,
  MarketplaceApiError,
  updatePrices,
  type PriceChange,
} from '../../api/marketplace'
import { formatDate, formatMoney, formatPerUnit } from '../marketplace/format'

type Action = 'update' | 'dismiss'

const SEND: Record<Action, (ids: string[]) => Promise<{ updated_count: number }>> = {
  update: updatePrices,
  dismiss: dismissPriceChanges,
}

function message(action: Action, count: number): string {
  if (action === 'update') return `${count} price${count === 1 ? '' : 's'} updated`
  return count === 1 ? 'Your price was kept' : `Your ${count} prices were kept`
}

function Change({
  change,
  busy,
  onReview,
}: {
  change: PriceChange
  busy: boolean
  onReview: (action: Action, ids: string[]) => void
}) {
  const before = change.previous_marketplace_price
  const packChanged = change.marketplace_pack_description !== change.pack_description
  return (
    <li>
      <div>
        <div className="strong">{change.product_name}</div>
        <div className="caption">
          Marketplace price {before === null ? 'is now' : `went from ${formatMoney(before)} to`}{' '}
          <strong className="secondary">{formatMoney(change.marketplace_price_per_pack)}</strong>{' '}
          for {change.marketplace_pack_description}
          {packChanged && ` (was ${change.pack_description})`} ={' '}
          <strong>
            {formatPerUnit(
              change.marketplace_price_per_pack,
              change.marketplace_pack_size_base_unit,
              change.kind,
            )}
          </strong>
        </div>
        <div className="caption">
          Your price: {formatMoney(change.my_price_per_pack)} for {change.pack_description}
          {/* Your pack is measured like your ingredient, which matches the product unless Update is refused */}
          {change.can_update && (
            <>
              {' '}
              ={' '}
              <strong>
                {formatPerUnit(
                  change.my_price_per_pack,
                  change.my_pack_size_base_unit,
                  change.kind,
                )}
              </strong>
            </>
          )}{' '}
          · {change.price_source}, updated {formatDate(change.price_updated_at)}
        </div>
        {change.update_refused_reason && (
          <div className="field-error">{change.update_refused_reason}</div>
        )}
      </div>
      <div className="field-row">
        <Button
          size="sm"
          disabled={busy}
          onClick={() => onReview('dismiss', [change.vendor_item_id])}
          aria-label={`Keep my price for ${change.product_name}`}
        >
          Keep my price
        </Button>
        <Button
          size="sm"
          variant="primary"
          disabled={busy || !change.can_update}
          onClick={() => onReview('update', [change.vendor_item_id])}
          aria-label={`Update ${change.product_name}`}
        >
          Update
        </Button>
      </div>
    </li>
  )
}

// changes: this vendor's pending changes; the page loads them again after onReviewed
export function PriceChangesDialog({
  vendorName,
  changes,
  onReviewed,
  onClose,
}: {
  vendorName: string
  changes: PriceChange[]
  onReviewed: (message: string, allReviewed: boolean) => void
  onClose: () => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function review(action: Action, ids: string[]) {
    setBusy(true)
    setError(null)
    try {
      const { updated_count } = await SEND[action](ids)
      onReviewed(message(action, updated_count), ids.length >= changes.length)
    } catch (err) {
      setError(
        err instanceof MarketplaceApiError ? err.message : 'Something went wrong. Try again.',
      )
    } finally {
      setBusy(false)
    }
  }

  const all = changes.map((c) => c.vendor_item_id)
  // Update all skips products now sold another way than their ingredient; those can only be kept
  const updatable = changes.filter((c) => c.can_update).map((c) => c.vendor_item_id)
  return (
    <Dialog
      open
      width={640}
      title={`Marketplace prices changed for ${vendorName}`}
      onClose={onClose}
      actions={
        <>
          <Button onClick={onClose}>Close</Button>
          <Button disabled={busy || all.length === 0} onClick={() => void review('dismiss', all)}>
            Keep all my prices
          </Button>
          <Button
            variant="primary"
            disabled={busy || updatable.length === 0}
            onClick={() => void review('update', updatable)}
          >
            Update all
          </Button>
        </>
      }
    >
      <p className="add-intro">
        Update to use the marketplace pack and price, or keep your own price (for example one you
        agreed with the vendor). You will see a product here again only if its price or pack changes
        again.
      </p>
      {error && (
        <div className="field-error" role="alert">
          {error}
        </div>
      )}
      <ul className="add-products price-changes">
        {changes.map((change) => (
          <Change
            key={change.vendor_item_id}
            change={change}
            busy={busy}
            onReview={(a, ids) => void review(a, ids)}
          />
        ))}
      </ul>
    </Dialog>
  )
}
