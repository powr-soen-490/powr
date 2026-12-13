// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { MenuItemSummary, Recipe, RecipeVersion } from '../../api/recipes'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { DateField } from '../../components/fields'
import { formatDate, todayIso } from './format'
import { REVIEW_REASONS } from './recipeDraft'

// Why the selected dish is read-only or needs checking, above its ingredients.
export function ItemNotes({ item, readOnly }: { item: MenuItemSummary; readOnly: boolean }) {
  return (
    <>
      {readOnly && (
        <div className="note">
          <Icon name="info" />
          Removed from the POS. Mapping is kept for past sales.
        </div>
      )}
      {item.status === 'needs_review' && (
        <div className="note">
          <Icon name="warning" />
          To check: {item.review_reasons.map((r) => REVIEW_REASONS[r]).join('; ')}
          {item.unmapped_modifiers.length > 0 && ` (${item.unmapped_modifiers.join(', ')})`}.
        </div>
      )}
    </>
  )
}

function versionCaption(recipe: Recipe | null, scheduled: RecipeVersion | null): string {
  const since = recipe ? `Current mapping since ${formatDate(recipe.version.effective_from)}. ` : ''
  const next = scheduled
    ? `A change is scheduled for ${formatDate(scheduled.effective_from)}; saving replaces it. `
    : ''
  return `${since}${next}Past sales keep the mapping they were sold with.`
}

// Which version is in use, the start date for the change, and Discard and Save.
export function EditorFooter({
  recipe,
  scheduled,
  error,
  startDate,
  onStartDate,
  readOnly,
  dirty,
  saving,
  canSave,
  onDiscard,
  onSave,
}: {
  recipe: Recipe | null
  scheduled: RecipeVersion | null
  error: string | null
  startDate: string
  onStartDate: (date: string) => void
  readOnly: boolean
  dirty: boolean
  saving: boolean
  canSave: boolean
  onDiscard: () => void
  onSave: () => void
}) {
  return (
    <div className="editor-footer">
      <div>
        <span className="caption">{versionCaption(recipe, scheduled)}</span>
        {error && (
          <p className="field-error" role="alert">
            {error}
          </p>
        )}
      </div>
      <div className="actions">
        <DateField
          compact
          label="Applies from"
          help="Empty means now"
          value={startDate}
          min={todayIso()}
          disabled={readOnly}
          onChange={onStartDate}
        />
        <Button disabled={!dirty || saving} onClick={onDiscard}>
          Discard
        </Button>
        <Button variant="primary" disabled={!dirty || saving || !canSave} onClick={onSave}>
          {saving ? 'Saving…' : 'Save mapping'}
        </Button>
      </div>
    </div>
  )
}
