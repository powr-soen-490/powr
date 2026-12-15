// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useId, useState, type KeyboardEvent, type ReactNode } from 'react'
import { searchIngredients, type Ingredient, type UnitGroup } from '../../api/recipes'
import { Button } from '../../components/Button'
import { NumberField, Select } from '../../components/fields'
import {
  parseQuantity,
  refFromIngredient,
  unitsFor,
  type DraftLine,
  type IngredientRef,
} from './recipeDraft'

// Asks the page to create a missing ingredient named `name`, then calls `pick` with it.
export type CreateIngredient = (name: string, pick: (ingredient: IngredientRef) => void) => void

// Active ingredients matching `text`, searched on the server as Marco types; `query` is the
// text the results are for, so a stale answer is never read as "no such ingredient".
function useIngredientSearch(text: string): { query: string | null; results: Ingredient[] } {
  const [search, setSearch] = useState<{ query: string | null; results: Ingredient[] }>({
    query: null,
    results: [],
  })
  useEffect(() => {
    let cancelled = false
    const query = text.trim()
    const timer = setTimeout(() => {
      searchIngredients(query)
        .then((results) => {
          if (!cancelled) setSearch({ query, results })
        })
        .catch(() => {
          if (!cancelled) setSearch({ query: null, results: [] })
        })
    }, 200)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [text])
  return search
}

// The ingredient the typed text names: the one clicked in the list, else an exact match.
function namedIngredient(
  chosen: IngredientRef | null,
  exact: Ingredient | undefined,
  typed: string,
): IngredientRef | null {
  if (chosen && chosen.name.toLowerCase() === typed) return chosen
  return exact ? refFromIngredient(exact) : null
}

// The units the picked ingredient can be measured in, and the one in use (its base unit until
// another is chosen).
function unitChoice(groups: UnitGroup[], picked: IngredientRef | null, unit: string) {
  if (!picked) return { units: [], chosenUnit: '' }
  const units = unitsFor(groups, picked)
  return { units, chosenUnit: units.includes(unit) ? unit : picked.baseUnit }
}

function unitOptions(picked: IngredientRef | null, units: string[]) {
  return picked ? units.map((u) => ({ value: u, label: u })) : [{ value: '', label: '—' }]
}

export function AddIngredientBar({
  groups,
  disabled,
  excludeIds,
  onAdd,
  onCreate,
  children,
}: {
  groups: UnitGroup[]
  disabled: boolean
  excludeIds: string[]
  onAdd: (line: DraftLine) => void
  onCreate: CreateIngredient
  children?: ReactNode // extra controls shown first, e.g. "adds / removes"
}) {
  const [text, setText] = useState('')
  const [chosen, setChosen] = useState<IngredientRef | null>(null)
  const [qty, setQty] = useState('')
  const [unit, setUnit] = useState('')
  const { query, results } = useIngredientSearch(text)

  const typed = text.trim().toLowerCase()
  const exact = results.find((i) => i.name.toLowerCase() === typed)
  const picked = namedIngredient(chosen, exact, typed)
  const { units, chosenUnit } = unitChoice(groups, picked, unit)
  const already = picked !== null && excludeIds.includes(picked.id)
  // A custom dropdown rather than a <datalist>: browsers don't reopen a datalist when its
  // options arrive after the keystroke, so server results would stay hidden.
  const searched = typed !== '' && query === text.trim()
  const matches = results.filter((i) => !excludeIds.includes(i.id)).slice(0, 8)
  // Typing a full name already picks it (so Add works), but the matches stay listed until one
  // is clicked: otherwise typing "beef" would show nothing, as if Beef didn't exist.
  const clicked = chosen !== null && chosen === picked
  const showResults = searched && !clicked && !already && !disabled

  function pick(ingredient: IngredientRef) {
    setChosen(ingredient)
    setText(ingredient.name)
  }

  function add() {
    if (!picked) return
    onAdd({ ingredient: picked, quantity: qty.trim(), unit: chosenUnit })
    setText('')
    setChosen(null)
    setQty('')
    setUnit('')
  }

  return (
    <div className="add-bar-wrap">
      <div className="add-bar">
        {children}
        <IngredientSearch
          text={text}
          disabled={disabled}
          matches={showResults ? matches : []}
          createName={showResults && !exact ? text.trim() : null}
          onText={setText}
          onPick={(ingredient) => pick(refFromIngredient(ingredient))}
          onCreate={() => onCreate(text.trim(), pick)}
        />
        <NumberField
          className="w-120"
          label="Quantity"
          placeholder="0"
          value={qty}
          disabled={disabled}
          onChange={setQty}
        />
        <Select
          className="w-100"
          label="Unit"
          value={chosenUnit}
          disabled={disabled || !picked}
          options={unitOptions(picked, units)}
          onChange={setUnit}
        />
        <Button
          variant="primary"
          icon="plus"
          disabled={disabled || !picked || already || parseQuantity(qty) === null}
          onClick={add}
        >
          Add
        </Button>
      </div>
      {already && (
        <p className="caption add-bar-hint">
          {picked.name} is already listed. Change its quantity instead.
        </p>
      )}
    </div>
  )
}

// The ingredient field with its results in a dropdown underneath, like a search engine's
// suggestions: arrow keys move through them, Enter picks, Escape closes. The last entry offers
// to create the typed name when no ingredient is called exactly that.
function IngredientSearch({
  text,
  disabled,
  matches,
  createName,
  onText,
  onPick,
  onCreate,
}: {
  text: string
  disabled: boolean
  matches: Ingredient[]
  createName: string | null
  onText: (text: string) => void
  onPick: (ingredient: Ingredient) => void
  onCreate: () => void
}) {
  const id = useId()
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const count = matches.length + (createName === null ? 0 : 1)
  const expanded = open && count > 0
  const current = active < count ? active : -1

  function choose(index: number) {
    setOpen(false)
    setActive(-1)
    if (index < matches.length) onPick(matches[index])
    else onCreate()
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      setOpen(true)
      if (count === 0) return
      const step = event.key === 'ArrowDown' ? 1 : -1
      setActive((current + step + count) % count)
    } else if (event.key === 'Enter' && expanded && current >= 0) {
      event.preventDefault()
      choose(current)
    } else if (event.key === 'Escape' && expanded) {
      event.preventDefault()
      setOpen(false)
    }
  }

  return (
    <div className="field grow combobox">
      <label htmlFor={id} className="field-label">
        Ingredient
      </label>
      <input
        id={id}
        className="input"
        type="text"
        role="combobox"
        aria-expanded={expanded}
        aria-controls={`${id}-list`}
        aria-autocomplete="list"
        aria-activedescendant={expanded && current >= 0 ? `${id}-${current}` : undefined}
        autoComplete="off"
        placeholder="Search ingredients, e.g. pita"
        value={text}
        disabled={disabled}
        onChange={(e) => {
          onText(e.target.value)
          setOpen(true)
          setActive(-1)
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={onKeyDown}
      />
      {expanded && (
        // mousedown would blur the input and close the list before the click lands.
        <ul
          id={`${id}-list`}
          className="combobox-list"
          role="listbox"
          aria-label="Matching ingredients"
          onMouseDown={(e) => e.preventDefault()}
        >
          {matches.map((ingredient, index) => (
            <li
              key={ingredient.id}
              id={`${id}-${index}`}
              role="option"
              aria-selected={index === current}
              className="combobox-option"
              onClick={() => choose(index)}
              onMouseEnter={() => setActive(index)}
            >
              {ingredient.name}
            </li>
          ))}
          {createName !== null && (
            <li
              id={`${id}-${matches.length}`}
              role="option"
              aria-selected={current === matches.length}
              className="combobox-option combobox-create"
              onClick={() => choose(matches.length)}
              onMouseEnter={() => setActive(matches.length)}
            >
              Create “{createName}”
            </li>
          )}
        </ul>
      )}
    </div>
  )
}
