// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// The Marketplace tab of the Vendors page (issue #186): vendors that deliver to the
// restaurant, and a side-by-side price comparison when Marco searches an ingredient.

import { useCallback, useEffect, useState } from 'react'
import { Alert } from '../../components/Alert'
import { Button } from '../../components/Button'
import { SearchField, Select } from '../../components/fields'
import { useToast } from '../../components/Toast'
import {
  comparePrices,
  isAddressMissing,
  listMarketplaceVendors,
  MarketplaceApiError,
  type AddToMyVendorsResult,
  type MarketplaceVendor,
  type PriceComparison,
} from '../../api/marketplace'
import { AddToMyVendorsDialog } from './AddToMyVendorsDialog'
import { MarketplaceVendorCards } from './MarketplaceVendorCards'
import { PriceComparisonTable } from './PriceComparisonTable'
import { COMPARISON_SORTS, sortComparisons, type ComparisonSort } from './format'
import { LoadingRegion, SkeletonCard } from '../../components/Skeleton'

// Waits this long after the last key press before searching, so typing "feta" sends one
// request instead of four.
export const SEARCH_DELAY_MS = 300

function errorMessage(error: unknown): string {
  return error instanceof MarketplaceApiError ? error.message : 'Something went wrong. Try again.'
}

function AddressNeeded({ onOpenRestaurantDetails }: { onOpenRestaurantDetails?: () => void }) {
  return (
    <section className="card marketplace-empty" aria-label="Address needed">
      <h2>Add your address to see vendors near you</h2>
      <p className="label">
        The marketplace only shows vendors that deliver to your restaurant, so it needs your address
        first.
      </p>
      {onOpenRestaurantDetails && (
        <Button variant="primary" onClick={onOpenRestaurantDetails}>
          Open Restaurant details
        </Button>
      )}
    </section>
  )
}

function addedMessage(result: AddToMyVendorsResult): string {
  const count = result.added_items.length
  const products = `${count} product${count === 1 ? '' : 's'}`
  if (result.created_vendor) return `${result.vendor.name} added to your vendors with ${products}.`
  if (count === 0) return `Those products were already in ${result.vendor.name}.`
  return `${products} added to ${result.vendor.name}.`
}

export function Marketplace({ onOpenRestaurantDetails }: { onOpenRestaurantDetails?: () => void }) {
  const { showToast } = useToast()
  const [vendors, setVendors] = useState<MarketplaceVendor[] | null>(null)
  const [addressMissing, setAddressMissing] = useState(false)
  // The vendors' error and the search's error are kept apart, so each clears on its own retry
  const [error, setError] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  // rows is null when the search for that query failed; error then says why
  const [results, setResults] = useState<{
    query: string
    rows: PriceComparison[] | null
    error?: string
  } | null>(null)
  const [sort, setSort] = useState<ComparisonSort>('price-asc')
  const [adding, setAdding] = useState<{ vendor: MarketplaceVendor; productId?: string } | null>(
    null,
  )
  // Bumped after an add, so the vendors and the comparison show the new "In my vendors"
  const [version, setVersion] = useState(0)

  const loadVendors = useCallback((isCancelled: () => boolean) => {
    listMarketplaceVendors()
      .then((found) => {
        if (isCancelled()) return
        setVendors(found)
        setError(null) // a later reload that works clears an earlier failure
      })
      .catch((err: unknown) => {
        if (isCancelled()) return
        if (isAddressMissing(err)) setAddressMissing(true)
        else setError(errorMessage(err))
      })
  }, [])

  useEffect(() => {
    let cancelled = false
    loadVendors(() => cancelled)
    return () => {
      cancelled = true
    }
  }, [loadVendors, version])

  const search = query.trim()
  useEffect(() => {
    if (!search || addressMissing) return
    let cancelled = false
    const timer = setTimeout(() => {
      comparePrices(search)
        .then((rows) => {
          if (!cancelled) setResults({ query: search, rows })
        })
        .catch((err: unknown) => {
          if (!cancelled) setResults({ query: search, rows: null, error: errorMessage(err) })
        })
    }, SEARCH_DELAY_MS)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [search, addressMissing, version])

  if (addressMissing) return <AddressNeeded onOpenRestaurantDetails={onOpenRestaurantDetails} />

  // undefined while this query is still being compared
  const shown = search && results?.query === search ? results : undefined

  function addButton(vendor: MarketplaceVendor, productId?: string) {
    const label = productId
      ? 'Add'
      : vendor.my_vendor_id
        ? 'Add more products'
        : 'Add to my vendors'
    return (
      <Button
        size="sm"
        variant={vendor.my_vendor_id ? 'secondary' : 'primary'}
        aria-label={productId ? `Add from ${vendor.name}` : undefined}
        onClick={() => setAdding({ vendor, productId })}
      >
        {label}
      </Button>
    )
  }

  function rowAction(row: PriceComparison) {
    const vendor = vendors?.find((v) => v.id === row.vendor?.id)
    return vendor ? addButton(vendor, row.id) : null
  }

  return (
    <>
      {error && <Alert title="Something went wrong.">{error}</Alert>}
      <section className="card flush" aria-label="Marketplace">
        <div className="filter-bar">
          <SearchField
            className="w-320"
            label="Search an ingredient"
            placeholder="e.g. feta"
            value={query}
            onChange={setQuery}
          />
          {search && (
            <Select
              className="w-260"
              label="Sort by"
              value={sort}
              options={COMPARISON_SORTS}
              onChange={(value) => setSort(value as ComparisonSort)}
            />
          )}
        </div>
        {search ? (
          shown === undefined ? (
            <p className="list-empty" role="status">
              Comparing prices…
            </p>
          ) : shown.rows === null ? (
            <p className="list-empty" role="alert">
              Couldn't compare prices for “{search}”. {shown.error}
            </p>
          ) : shown.rows.length === 0 ? (
            <p className="list-empty">
              No vendor near you sells “{search}”. Try another ingredient.
            </p>
          ) : (
            <PriceComparisonTable rows={sortComparisons(shown.rows, sort)} action={rowAction} />
          )
        ) : (
          <div className="marketplace-browse">
            <p className="label">
              Vendors that deliver to your restaurant. Search an ingredient to compare their prices.
            </p>
            {vendors === null ? (
              !error && (
                <LoadingRegion label="Loading vendors…" className="skeleton-grid">
                  <SkeletonCard lines={3} />
                  <SkeletonCard lines={3} />
                  <SkeletonCard lines={3} />
                </LoadingRegion>
              )
            ) : (
              <MarketplaceVendorCards vendors={vendors} action={(vendor) => addButton(vendor)} />
            )}
          </div>
        )}
      </section>
      {adding && (
        <AddToMyVendorsDialog
          vendor={adding.vendor}
          preselectProductId={adding.productId}
          onClose={() => setAdding(null)}
          onAdded={(result) => {
            setAdding(null)
            showToast(addedMessage(result))
            setVersion((v) => v + 1)
          }}
        />
      )}
    </>
  )
}
