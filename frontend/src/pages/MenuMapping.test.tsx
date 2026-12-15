// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ToastProvider } from '../components/Toast'
import { MenuMapping } from './MenuMapping'

const GYRO = {
  id: 'item-gyro',
  name: 'BEEF AND LAMB GYRO PITA',
  price: '9.95',
  is_active: true,
  status: 'unmapped',
  review_reasons: [],
  unmapped_modifiers: [],
  revenue_90d: '1046.95',
  recipe_effective_from: null,
}
const SALAD = {
  id: 'item-salad',
  name: 'Greek Village Salad',
  price: '12.50',
  is_active: true,
  status: 'mapped',
  review_reasons: [],
  unmapped_modifiers: [],
  revenue_90d: '473.21',
  recipe_effective_from: '2026-11-01',
}
const OVERVIEW = {
  coverage: {
    items_total: 2,
    items_mapped: 1,
    item_share: '0.5',
    revenue_total: '1520.16',
    revenue_mapped: '473.21',
    revenue_share: '0.31',
  },
  items: [GYRO, SALAD],
}

// Answers each GET the page makes; the gyro has no recipe yet (404) and no modifiers.
function backend() {
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input)
      if (url.endsWith('/api/menu-items')) return Promise.resolve(Response.json(OVERVIEW))
      if (url.endsWith('/api/units')) return Promise.resolve(Response.json([]))
      if (url.endsWith('/recipe')) return Promise.resolve(new Response(null, { status: 404 }))
      if (url.endsWith('/recipe/versions') || url.endsWith('/modifiers'))
        return Promise.resolve(Response.json([]))
      return Promise.resolve(new Response(null, { status: 404 }))
    }),
  )
}

beforeEach(backend)
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function renderPage() {
  return render(
    <ToastProvider>
      <MenuMapping />
    </ToastProvider>,
  )
}

describe('Menu Mapping page', () => {
  it('shows how much of the menu and of sales is mapped', async () => {
    renderPage()

    expect(await screen.findByText('2 dishes from Toast')).toBeTruthy()
    const progress = screen.getByRole('region', { name: 'Mapping progress' })
    expect(within(progress).getByText('1 of 2 mapped')).toBeTruthy()
    expect(within(progress).getByText('31% of sales')).toBeTruthy()
  })

  it('shows Toast capitals as a readable name, with the Toast name above it', async () => {
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Beef and lamb gyro pita' })).toBeTruthy()
    expect(screen.getByText('On Toast as “BEEF AND LAMB GYRO PITA” · $9.95')).toBeTruthy()
    const list = screen.getByRole('region', { name: 'Menu items' })
    expect(within(list).getByText('Beef and lamb gyro pita')).toBeTruthy()
    expect(within(list).getByText('Greek Village Salad')).toBeTruthy()
  })

  it('opens the photo area for the selected dish and shows thumbnails in the list', async () => {
    const { container } = renderPage()
    await screen.findByRole('heading', { name: 'Beef and lamb gyro pita' })

    expect(container.querySelectorAll('.dish-row .mm-dish-picture')).toHaveLength(2)
    const toggle = screen.getByRole('button', { name: 'Add photo' })
    expect(toggle.getAttribute('aria-expanded')).toBe('false')

    toggle.click()

    expect(await screen.findByText('Drag and drop a dish photo')).toBeTruthy()
  })

  it('explains extras and changes in kitchen words', async () => {
    renderPage()

    expect(
      await screen.findByRole('heading', { name: 'Extras and changes from Toast' }),
    ).toBeTruthy()
    expect(screen.getByText(/When a guest asks for “no onions”/)).toBeTruthy()
  })
})
