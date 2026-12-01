// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// The Marketplace tab of the Vendors page (issue #186): vendors that deliver to the
// restaurant, and a side-by-side price comparison when Marco searches an ingredient.

import { useEffect, useState } from 'react'
import { Alert } from '../../components/Alert'
import { Button } from '../../components/Button'
import { SearchField, Select } from '../../components/fields'
import {
  comparePrices,
  isAddressMissing,
  listMarketplaceVendors,
  MarketplaceApiError,
  type MarketplaceVendor,
  type PriceComparison,
} from '../../api/marketplace'
import { MarketplaceVendorCards } from './MarketplaceVendorCards'
import { PriceComparisonTable } from './PriceComparisonTable'
import { COMPARISON_SORTS, sortComparisons, type ComparisonSort } from './format'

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
        The marketplace only shows vendors that deliver to your restaurant, so it needs your
        address first.
      </p>
      {onOpenRestaurantDetails && (
        <Button variant="primary" onClick={onOpenRestaurantDetails}>Open Restaurant details</Button>
      )}
    </section>
  )
}

export function Marketplace({ onOpenRestaurantDetails }: { onOpenRestaurantDetails?: () => void }) {
  const [vendors, setVendors] = useState<MarketplaceVendor[] | null>(null)
  const [addressMissing, setAddressMissing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<{ query: string; rows: PriceComparison[] } | null>(null)
  const [sort, setSort] = useState<ComparisonSort>('price-asc')

  useEffect(() => {
    let cancelled = false
    listMarketplaceVendors()
      .then((found) => {
        if (!cancelled) setVendors(found)
      })
      .catch((err: unknown) => {
        if (cancelled) return
        if (isAddressMissing(err)) setAddressMissing(true)
        else setError(errorMessage(err))
      })
    return () => {
      cancelled = true
    }
  }, [])

  const search = query.trim()
  useEffect(() => {
    if (!search || addressMissing) return
    let cancelled = false
    const timer = setTimeout(() => {
      comparePrices(search)
        .then((rows) => {
          if (!cancelled) {
            setResults({ query: search, rows })
            setError(null)
          }
        })
        .catch((err: unknown) => {
          if (!cancelled) setError(errorMessage(err))
        })
    }, SEARCH_DELAY_MS)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [search, addressMissing])

  if (addressMissing) return <AddressNeeded onOpenRestaurantDetails={onOpenRestaurantDetails} />

  const shownResults = search && results?.query === search ? results.rows : null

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
          shownResults === null ? (
            <p className="list-empty" role="status">Comparing prices…</p>
          ) : shownResults.length === 0 ? (
            <p className="list-empty">No vendor near you sells “{search}”. Try another ingredient.</p>
          ) : (
            <PriceComparisonTable rows={sortComparisons(shownResults, sort)} />
          )
        ) : (
          <div className="marketplace-browse">
            <p className="label">
              Vendors that deliver to your restaurant. Search an ingredient to compare their prices.
            </p>
            {vendors === null ? (
              !error && <p className="list-empty" role="status">Loading vendors…</p>
            ) : (
              <MarketplaceVendorCards vendors={vendors} />
            )}
          </div>
        )}
      </section>
    </>
  )
}
