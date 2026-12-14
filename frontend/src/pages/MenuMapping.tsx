// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useRef, useState } from 'react'
import { type MenuItemSummary, type MenuModifier, type MenuOverview } from '../api/recipes'
import { PageHeader } from '../layout/PageHeader'
import { Button } from '../components/Button'
import { Dialog } from '../components/Dialog'
import { useToast } from '../components/Toast'
import { readableDishName } from '../lib/dishName'
import { useMediaQuery } from '../lib/useMediaQuery'
import { DishPanel } from './menu-mapping/DishPanel'
import { EditorFooter, ItemNotes } from './menu-mapping/EditorParts'
import { percent } from './menu-mapping/format'
import { IngredientsCard } from './menu-mapping/IngredientsCard'
import { MappingProgress } from './menu-mapping/MappingProgress'
import { ModifierDialog } from './menu-mapping/ModifierDialog'
import { ModifiersCard } from './menu-mapping/ModifiersCard'
import { NewIngredientDialog } from './menu-mapping/NewIngredientDialog'
import { visibleModifiers, type IngredientRef } from './menu-mapping/recipeDraft'
import { useRecipeDraft } from './menu-mapping/useRecipeDraft'
import { useMenu } from './menu-mapping/useMenu'
import './MenuMapping.css'
import { LoadingRegion, SkeletonCard, SkeletonRows } from '../components/Skeleton'

const SUBTITLE = 'Tell POWR what goes into each dish, so every sale counts in the forecast.'

type Menu = ReturnType<typeof useMenu>

export function MenuMapping() {
  const menu = useMenu()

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
  if (menu.overview === null) {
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
  return <MenuEditor menu={menu} overview={menu.overview} />
}

// What the editor shows instead of the recipe: no dish, a load error, or the dish loading.
function EditorPlaceholder({ item, menu }: { item: MenuItemSummary | null; menu: Menu }) {
  if (item === null)
    return (
      <p className="list-empty">No menu items yet. Import sales from Toast to bring in the menu.</p>
    )
  if (menu.detailError)
    return (
      <p className="field-error" role="alert">
        {menu.detailError}
      </p>
    )
  return (
    <LoadingRegion label={`Loading ${readableDishName(item.name)}…`}>
      <SkeletonCard lines={4} media />
    </LoadingRegion>
  )
}

// The dish list and the selected dish's recipe, once the menu has loaded.
function MenuEditor({ menu, overview }: { menu: Menu; overview: MenuOverview }) {
  const { showToast } = useToast()
  const { groups, selectedId, loaded } = menu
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

  const item = overview.items.find((i) => i.id === selectedId) ?? null
  const recipe = useRecipeDraft(menu, item, showToast)
  const { current, dirty, setDraft } = recipe
  const readOnly = item !== null && !item.is_active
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
    recipe.reset()
    menu.setDetailError(null)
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

  const editor =
    item === null || menu.detailError || loaded === null ? (
      <EditorPlaceholder item={item} menu={menu} />
    ) : (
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
          error={recipe.error}
          startDate={recipe.startDate}
          onStartDate={recipe.setStartDate}
          readOnly={readOnly}
          dirty={dirty}
          saving={recipe.saving}
          canSave={recipe.canSave}
          onDiscard={recipe.discard}
          onSave={() => void recipe.save()}
        />
      </>
    )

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
