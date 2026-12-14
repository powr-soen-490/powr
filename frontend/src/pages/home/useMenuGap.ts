// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import { getMenuOverview } from '../../api/recipes'
import { countItems } from '../menu-mapping/recipeDraft'

export type MenuGap = { total: number; unmapped: number; salesShare: number | null }

// How many menu items the forecast can't count yet, counted exactly like the Unmapped filter on
// Menu Mapping (same data, same function), so the two pages always show the same number.
// undefined while loading; null when the Menu Mapping page is off or the menu can't be read, and
// Home then leaves the menu step out.
export function useMenuGap(enabled: boolean): MenuGap | null | undefined {
  const [gap, setGap] = useState<MenuGap | null | undefined>(undefined)

  useEffect(() => {
    if (!enabled) return
    let cancelled = false
    getMenuOverview()
      .then((overview) => {
        if (cancelled) return
        const unmapped = countItems(overview.items).unmapped
        const mapped = overview.coverage.revenue_share
        setGap({
          total: overview.items.length,
          unmapped,
          salesShare: mapped === null ? null : 1 - Number(mapped),
        })
      })
      .catch(() => {
        // Not allowed or offline: no step rather than a wrong number.
        if (!cancelled) setGap(null)
      })
    return () => {
      cancelled = true
    }
  }, [enabled])

  return enabled ? gap : null
}

// "Their sales aren't counted yet" with the share of sales at stake when it is known.
export function describeGap(gap: MenuGap): string {
  if (gap.salesShare === null || gap.salesShare <= 0)
    return "Their sales aren't counted in the forecast yet"
  const share = Math.round(gap.salesShare * 100)
  return `They make ${share < 1 ? 'under 1' : share}% of your sales, which the forecast can't count yet`
}
