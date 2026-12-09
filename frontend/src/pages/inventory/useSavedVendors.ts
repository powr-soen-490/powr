// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import { listPriceChanges, type PriceChange } from '../../api/marketplace'
import { listVendors, type ApiVendor } from '../../api/vendors'

// The vendors saved on the server and the marketplace price changes of their copied items.
// Loaded again each time `active` turns on (My vendors is shown, so vendors added on the
// Marketplace tab appear) and on reload().
export function useSavedVendors(active: boolean) {
  // null while there are none: the mockup's sample vendors are shown instead
  const [savedVendors, setSavedVendors] = useState<ApiVendor[] | null>(null)
  // False until the first answer about the saved vendors, so the vendor cards show skeletons.
  const [vendorsLoaded, setVendorsLoaded] = useState(false)
  const [priceChanges, setPriceChanges] = useState<PriceChange[]>([])
  const [reloads, setReloads] = useState(0)

  useEffect(() => {
    if (!active) return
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
  }, [active, reloads])

  const reload = () => setReloads((n) => n + 1)
  return { savedVendors, vendorsLoaded, priceChanges, reload }
}
