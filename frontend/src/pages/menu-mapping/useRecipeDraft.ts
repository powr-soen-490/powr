// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { saveRecipe, type MenuItemSummary } from '../../api/recipes'
import { readableDishName } from '../../lib/dishName'
import { errorMessage, formatDate } from './format'
import {
  draftFromRecipe,
  draftProblem,
  effectiveFromDate,
  sameDraft,
  toSave,
  type Draft,
} from './recipeDraft'
import { loadDetail, type useMenu } from './useMenu'

// The unsaved changes to the selected dish's recipe, and saving them.
// onSaved gets the message to show once the recipe is saved.
export function useRecipeDraft(
  menu: ReturnType<typeof useMenu>,
  item: MenuItemSummary | null,
  onSaved: (message: string) => void,
) {
  const { loaded } = menu
  const [draft, setDraft] = useState<Draft | null>(null)
  const [startDate, setStartDate] = useState('')
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)

  const saved = draftFromRecipe(loaded?.recipe ?? null)
  const current = draft ?? saved
  const dirty = draft !== null && !sameDraft(draft, saved)
  const modifierNames = new Map((loaded?.modifiers ?? []).map((m) => [m.id, m.name]))
  const problem = dirty ? draftProblem(current, modifierNames) : null

  // Drops the changes, as when the user discards them or picks another dish.
  function discard() {
    setDraft(null)
    setSaveError(null)
  }

  function reset() {
    discard()
    setStartDate('')
  }

  async function save() {
    if (!item || !draft) return
    setSaving(true)
    setSaveError(null)
    try {
      const effectiveFrom = effectiveFromDate(startDate, new Date())
      await saveRecipe(item.id, toSave(draft, effectiveFrom))
      const [next] = await Promise.all([loadDetail(item.id), menu.refreshOverview()])
      menu.setDetail(next)
      setDraft(null)
      setStartDate('')
      const name = readableDishName(item.name)
      onSaved(
        effectiveFrom
          ? `${name} mapping saved; it applies from ${formatDate(effectiveFrom)}`
          : `${name} mapping saved`,
      )
    } catch (e) {
      setSaveError(errorMessage(e))
    } finally {
      setSaving(false)
    }
  }

  return {
    current,
    dirty,
    error: problem ?? saveError,
    canSave: problem === null,
    startDate,
    setStartDate,
    saving,
    setDraft,
    discard,
    reset,
    save,
  }
}
