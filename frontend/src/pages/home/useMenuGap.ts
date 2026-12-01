// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import { getMenuOverview } from '../../api/recipes'
import { countItems } from '../menu-mapping/recipeDraft'

export type MenuGap = { unmapped: number; salesShare: number | null }

// How many menu items the forecast can't count yet, counted exactly like the Unmapped filter on
// Menu Mapping (same data, same function), so the two pages always show the same number. null while loading, when the
// Menu Mapping page is off, or when the menu can't be read: Home then shows no task.
export function useMenuGap(enabled: boolean): MenuGap | null {
  const [gap, setGap] = useState<MenuGap | null>(null)

  useEffect(() => {
    if (!enabled) return
    let cancelled = false
    getMenuOverview()
      .then((overview) => {
        if (cancelled) return
        const unmapped = countItems(overview.items).unmapped
        const mapped = overview.coverage.revenue_share
        setGap({ unmapped, salesShare: mapped === null ? null : 1 - Number(mapped) })
      })
      .catch(() => {
        // Not allowed or offline: no task rather than a wrong number.
      })
    return () => {
      cancelled = true
    }
  }, [enabled])

  return enabled ? gap : null
}

// "Their sales aren't counted yet" with the share of sales at stake when it is known.
export function describeGap(gap: MenuGap): string {
  if (gap.salesShare === null || gap.salesShare <= 0) return "Their sales aren't counted in the forecast yet"
  const share = Math.round(gap.salesShare * 100)
  return `They make ${share < 1 ? 'under 1' : share}% of your sales, which the forecast can't count yet`
}
