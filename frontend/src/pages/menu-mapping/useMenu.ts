// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useCallback, useEffect, useState } from 'react'
import {
  getMenuOverview,
  getRecipe,
  getUnits,
  listItemModifiers,
  listRecipeVersions,
  type MenuModifier,
  type MenuOverview,
  type Recipe,
  type RecipeVersion,
  type UnitGroup,
} from '../../api/recipes'
import { errorMessage } from './format'

// Everything saved for one menu item: its mapping, past and scheduled versions, and its modifiers.
export interface ItemDetail {
  itemId: string
  recipe: Recipe | null
  versions: RecipeVersion[]
  modifiers: MenuModifier[]
}

export function loadDetail(itemId: string): Promise<ItemDetail> {
  return Promise.all([
    getRecipe(itemId),
    listRecipeVersions(itemId),
    listItemModifiers(itemId),
  ]).then(([recipe, versions, modifiers]) => ({ itemId, recipe, versions, modifiers }))
}

// Loads the menu and units once, then the selected item's detail whenever the selection changes.
// The first item is selected once the menu has loaded.
export function useMenu() {
  const [overview, setOverview] = useState<MenuOverview | null>(null)
  const [groups, setGroups] = useState<UnitGroup[]>([])
  const [loadError, setLoadError] = useState<string | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [detail, setDetail] = useState<ItemDetail | null>(null)
  const [detailError, setDetailError] = useState<string | null>(null)

  const refreshOverview = useCallback(
    () =>
      getMenuOverview().then((next) => {
        setOverview(next)
        setSelectedId((current) => current ?? next.items[0]?.id ?? null)
      }),
    [],
  )

  useEffect(() => {
    Promise.all([refreshOverview(), getUnits().then(setGroups)]).catch((e: unknown) =>
      setLoadError(errorMessage(e)),
    )
  }, [refreshOverview])

  useEffect(() => {
    if (selectedId === null) return
    let cancelled = false
    loadDetail(selectedId)
      .then((next) => {
        if (!cancelled) setDetail(next)
      })
      .catch((e: unknown) => {
        if (!cancelled) setDetailError(errorMessage(e))
      })
    return () => {
      cancelled = true
    }
  }, [selectedId])

  // Only the selected item's detail counts; an older one may still be in state while the next loads.
  const loaded = detail !== null && detail.itemId === selectedId ? detail : null

  return {
    overview,
    groups,
    loadError,
    selectedId,
    setSelectedId,
    loaded,
    setDetail,
    detailError,
    setDetailError,
    refreshOverview,
  }
}
