// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ToastProvider } from '../components/Toast'
import { MenuMapping } from './MenuMapping'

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
const GYRO = {
  ...SALAD,
  id: 'item-gyro',
  name: 'BEEF AND LAMB GYRO PITA',
  status: 'unmapped',
  recipe_effective_from: null,
}
const OVERVIEW = {
  coverage: {
    items_total: 2,
    items_mapped: 1,
    item_share: '0.5',
    revenue_total: '946.42',
    revenue_mapped: '473.21',
    revenue_share: '0.5',
  },
  items: [SALAD, GYRO],
}
const UNITS = [
  { kind: 'mass', base_unit: 'g', units: ['g', 'kg'], factors: { g: '1', kg: '1000' } },
]
// The salad's current recipe: 100 g of feta at 2 cents a gram.
const RECIPE = {
  menu_item_id: SALAD.id,
  menu_item_name: SALAD.name,
  version: {
    id: 'v1',
    effective_from: '2026-11-01',
    status: 'current',
    menu_item_name: SALAD.name,
    menu_item_price: '12.50',
    created_by_email: null,
    created_at: '2026-11-01T12:00:00Z',
  },
  lines: [
    {
      ingredient_id: 'feta',
      ingredient_name: 'Feta',
      quantity: '100',
      base_unit: 'g',
      entered_quantity: '100',
      entered_unit: 'g',
      cost: '2.00',
      unit_cost: '0.02',
      vendor_name: 'Sysco',
      ingredient_active: true,
    },
  ],
  modifier_lines: [],
  total_cost: '2.00',
}

let saveStatus = 200
const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
  const url = String(input)
  if (init?.method === 'PUT') {
    if (saveStatus !== 200)
      return Promise.resolve(Response.json({ detail: 'Recipe not saved' }, { status: saveStatus }))
    return Promise.resolve(Response.json(RECIPE))
  }
  if (url.endsWith('/api/menu-items')) return Promise.resolve(Response.json(OVERVIEW))
  if (url.endsWith('/api/units')) return Promise.resolve(Response.json(UNITS))
  if (url.endsWith(`${SALAD.id}/recipe`)) return Promise.resolve(Response.json(RECIPE))
  if (url.endsWith('/recipe/versions') || url.endsWith('/modifiers'))
    return Promise.resolve(Response.json([]))
  return Promise.resolve(new Response(null, { status: 404 }))
})

beforeEach(() => {
  saveStatus = 200
  fetchMock.mockClear()
  vi.stubGlobal('fetch', fetchMock)
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

// Renders the page with the salad selected and returns its feta quantity field.
async function openSalad() {
  render(
    <ToastProvider>
      <MenuMapping />
    </ToastProvider>,
  )
  return (await screen.findByLabelText('Quantity of Feta')) as HTMLInputElement
}

function saveButton() {
  return screen.getByRole('button', { name: 'Save mapping' }) as HTMLButtonElement
}

describe('Menu Mapping recipe editor', () => {
  it('saves a changed quantity and says so', async () => {
    const quantity = await openSalad()
    expect(saveButton().disabled).toBe(true)

    fireEvent.change(quantity, { target: { value: '150' } })
    saveButton().click()

    expect(await screen.findByText('Greek Village Salad mapping saved')).toBeTruthy()
    const put = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT')
    expect(String(put?.[0])).toContain(`/api/menu-items/${SALAD.id}/recipe`)
    const body = JSON.parse(String(put?.[1]?.body))
    expect(body.lines).toEqual([{ ingredient_id: 'feta', quantity: '150', unit: 'g' }])
  })

  it('shows the error when saving fails and keeps the changes', async () => {
    saveStatus = 500
    const quantity = await openSalad()

    fireEvent.change(quantity, { target: { value: '150' } })
    saveButton().click()

    await waitFor(() => expect(saveButton().disabled).toBe(false))
    expect(screen.queryByText('Greek Village Salad mapping saved')).toBeNull()
    expect(quantity.value).toBe('150')
  })

  it('discards changes back to the saved recipe', async () => {
    const quantity = await openSalad()

    fireEvent.change(quantity, { target: { value: '150' } })
    screen.getByRole('button', { name: 'Discard' }).click()

    await waitFor(() => expect(quantity.value).toBe('100'))
    expect(saveButton().disabled).toBe(true)
  })

  it('refuses to save a quantity of zero', async () => {
    const quantity = await openSalad()

    fireEvent.change(quantity, { target: { value: '0' } })

    expect(await screen.findByText('Above 0')).toBeTruthy()
    expect(saveButton().disabled).toBe(true)
  })

  it('removes an ingredient from the recipe', async () => {
    await openSalad()

    screen.getByRole('button', { name: 'Remove Feta' }).click()

    expect(await screen.findByText(/No ingredients yet/)).toBeTruthy()
  })

  it('asks before leaving a dish with unsaved changes', async () => {
    const quantity = await openSalad()
    fireEvent.change(quantity, { target: { value: '150' } })
    const list = screen.getByRole('region', { name: 'Menu items' })

    within(list).getByText('Beef and lamb gyro pita').click()
    const dialog = await screen.findByRole('dialog', { name: 'Leave without saving?' })
    within(dialog).getByRole('button', { name: 'Keep editing' }).click()
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(quantity.value).toBe('150')

    within(list).getByText('Beef and lamb gyro pita').click()
    const again = await screen.findByRole('dialog', { name: 'Leave without saving?' })
    within(again).getByRole('button', { name: 'Discard changes' }).click()

    expect(await screen.findByRole('heading', { name: 'Beef and lamb gyro pita' })).toBeTruthy()
  })
})
