// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import type { MenuItemSummary } from '../../api/recipes'
import { SearchField } from '../../components/fields'
import { DishList } from './DishList'
import { countItems, filterItems, type ItemFilter } from './recipeDraft'

// The mockup's plain words for each status: unmapped is still to do, needs review is to check.
const STATUS_FILTERS: { value: ItemFilter; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'unmapped', label: 'To do' },
  { value: 'needs_review', label: 'To check' },
  { value: 'mapped', label: 'Done' },
]

// The left column: search, status filters and the list of dishes.
export function DishPanel({
  items,
  selectedId,
  onSelect,
}: {
  items: MenuItemSummary[]
  selectedId: string | null
  onSelect: (id: string) => void
}) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<ItemFilter>('all')
  const counts = countItems(items)

  return (
    <section className="card flush dish-panel mm-dishes" aria-label="Menu items">
      <div className="panel-filters">
        <SearchField
          label="Search menu items"
          placeholder="e.g. souvlaki"
          value={query}
          onChange={setQuery}
        />
        <div className="mm-chips" role="group" aria-label="Filter by status">
          {STATUS_FILTERS.map(({ value, label }) => (
            <button
              key={value}
              type="button"
              className={filter === value ? 'on' : undefined}
              aria-pressed={filter === value}
              onClick={() => setFilter(value)}
            >
              {label} {counts[value]}
            </button>
          ))}
        </div>
      </div>
      <DishList
        items={filterItems(items, query, filter)}
        selectedId={selectedId}
        onSelect={onSelect}
      />
    </section>
  )
}
