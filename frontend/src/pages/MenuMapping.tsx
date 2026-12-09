// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useRef, useState } from 'react'
import { saveRecipe, type MenuModifier } from '../api/recipes'
import { PageHeader } from '../layout/PageHeader'
import { Button } from '../components/Button'
import { Dialog } from '../components/Dialog'
import { useToast } from '../components/Toast'
import { readableDishName } from '../lib/dishName'
import { useMediaQuery } from '../lib/useMediaQuery'
import { DishPanel } from './menu-mapping/DishPanel'
import { EditorFooter, ItemNotes } from './menu-mapping/EditorParts'
import { errorMessage, formatDate, percent } from './menu-mapping/format'
import { IngredientsCard } from './menu-mapping/IngredientsCard'
import { MappingProgress } from './menu-mapping/MappingProgress'
import { ModifierDialog } from './menu-mapping/ModifierDialog'
import { ModifiersCard } from './menu-mapping/ModifiersCard'
import { NewIngredientDialog } from './menu-mapping/NewIngredientDialog'
import {
  draftFromRecipe,
  draftProblem,
  effectiveFromDate,
  sameDraft,
  toSave,
  visibleModifiers,
  type Draft,
  type IngredientRef,
} from './menu-mapping/recipeDraft'
import { loadDetail, useMenu } from './menu-mapping/useMenu'
import './MenuMapping.css'
import { LoadingRegion, SkeletonCard, SkeletonRows } from '../components/Skeleton'

const SUBTITLE = 'Tell POWR what goes into each dish, so every sale counts in the forecast.'

export function MenuMapping() {
  const { showToast } = useToast()
  const menu = useMenu()
  const { overview, groups, selectedId, loaded } = menu
  const [draft, setDraft] = useState<Draft | null>(null)
  const [startDate, setStartDate] = useState('')
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [pendingId, setPendingId] = useState<string | null>(null)
  const [editing, setEditing] = useState<MenuModifier | null>(null)
  const [creating, setCreating] = useState<{
    name: string
    pick: (i: IngredientRef) => void
  } | null>(null)
  const [showAllModifiers, setShowAllModifiers] = useState(false)
  const editorRef = useRef<HTMLDivElement>(null)
  // Matches the 900px rule in MenuMapping.css that stacks the editor under the list.
  const stacked = useMediaQuery('(max-width: 900px)')

  if (menu.loadError) {
    return (
      <>
        <PageHeader title="Menu mapping" subtitle={SUBTITLE} />
        <p className="field-error" role="alert">
          {menu.loadError}
        </p>
      </>
    )
  }
  if (overview === null) {
    return (
      <LoadingRegion label="Loading the menu…" className="mm-loading">
        <SkeletonCard lines={1} />
        <div className="skeleton-split">
          <div className="card">
            <SkeletonRows rows={7} />
          </div>
          <SkeletonCard lines={5} />
        </div>
      </LoadingRegion>
    )
  }

  const item = overview.items.find((i) => i.id === selectedId) ?? null
  const saved = draftFromRecipe(loaded?.recipe ?? null)
  const current = draft ?? saved
  const dirty = draft !== null && !sameDraft(draft, saved)
  const readOnly = item !== null && !item.is_active
  const modifierNames = new Map((loaded?.modifiers ?? []).map((m) => [m.id, m.name]))
  const problem = dirty ? draftProblem(current, modifierNames) : null
  const onCreate = (name: string, pick: (i: IngredientRef) => void) => setCreating({ name, pick })

  function select(id: string) {
    if (id === selectedId) {
      showEditor()
      return
    }
    if (dirty) setPendingId(id)
    else switchTo(id)
  }

  function switchTo(id: string) {
    setDraft(null)
    setSaveError(null)
    menu.setDetailError(null)
    setStartDate('')
    setShowAllModifiers(false)
    setPendingId(null)
    menu.setSelectedId(id)
    showEditor()
  }

  // Stacked (a phone or a narrow window), the editor is below the dish list: bring it up so the
  // tap visibly does something.
  function showEditor() {
    if (!stacked) return
    requestAnimationFrame(() =>
      editorRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' }),
    )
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
      showToast(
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

  let editor
  if (item === null)
    editor = (
      <p className="list-empty">No menu items yet. Import sales from Toast to bring in the menu.</p>
    )
  else if (menu.detailError)
    editor = (
      <p className="field-error" role="alert">
        {menu.detailError}
      </p>
    )
  else if (loaded === null) {
    editor = (
      <LoadingRegion label={`Loading ${readableDishName(item.name)}…`}>
        <SkeletonCard lines={4} media />
      </LoadingRegion>
    )
  } else {
    editor = (
      <>
        <ItemNotes item={item} readOnly={readOnly} />
        <IngredientsCard
          item={item}
          draft={current}
          groups={groups}
          readOnly={readOnly}
          onChange={setDraft}
          onCreate={onCreate}
        />
        <ModifiersCard
          modifiers={visibleModifiers(loaded.modifiers, current, showAllModifiers)}
          totalCount={loaded.modifiers.length}
          showAll={showAllModifiers}
          draft={current}
          readOnly={readOnly}
          onToggleAll={() => setShowAllModifiers(!showAllModifiers)}
          onEdit={setEditing}
        />
        <EditorFooter
          recipe={loaded.recipe}
          scheduled={loaded.versions.find((v) => v.status === 'scheduled') ?? null}
          error={problem ?? saveError}
          startDate={startDate}
          onStartDate={setStartDate}
          readOnly={readOnly}
          dirty={dirty}
          saving={saving}
          canSave={problem === null}
          onDiscard={() => {
            setDraft(null)
            setSaveError(null)
          }}
          onSave={() => void save()}
        />
      </>
    )
  }

  return (
    <>
      <header className="mm-header">
        <div>
          <p className="mm-kicker">{overview.coverage.items_total} dishes from Toast</p>
          <h1>Menu mapping</h1>
          <p className="subtitle">{SUBTITLE}</p>
        </div>
        <MappingProgress coverage={overview.coverage} percent={percent} />
      </header>

      <div className="split">
        <DishPanel items={overview.items} selectedId={selectedId} onSelect={select} />
        <div ref={editorRef} className="editor mm-editor" aria-label="Selected menu item">
          {editor}
        </div>
      </div>

      {editing && (
        <ModifierDialog
          modifier={editing}
          lines={current.modifierLines.filter((line) => line.modifierId === editing.id)}
          groups={groups}
          hidden={creating !== null}
          onClose={() => setEditing(null)}
          onCreate={onCreate}
          onApply={(lines) => {
            setDraft({
              ...current,
              modifierLines: [
                ...current.modifierLines.filter((l) => l.modifierId !== editing.id),
                ...lines,
              ],
            })
            setEditing(null)
          }}
        />
      )}

      {creating && (
        <NewIngredientDialog
          name={creating.name}
          groups={groups}
          onClose={() => setCreating(null)}
          onCreated={(ingredient) => {
            creating.pick(ingredient)
            setCreating(null)
            showToast(`${ingredient.name} created`)
          }}
        />
      )}

      <Dialog
        open={pendingId !== null}
        title="Leave without saving?"
        onClose={() => setPendingId(null)}
        actions={
          <>
            <Button onClick={() => setPendingId(null)}>Keep editing</Button>
            <Button variant="danger" onClick={() => pendingId && switchTo(pendingId)}>
              Discard changes
            </Button>
          </>
        }
      >
        You have unsaved changes to {item ? readableDishName(item.name) : 'this dish'}. If you
        leave, they'll be lost.
      </Dialog>
    </>
  )
}
