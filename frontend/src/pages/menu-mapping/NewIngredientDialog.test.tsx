// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { act } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import type { UnitGroup } from '../../api/recipes'
import { NewIngredientDialog } from './NewIngredientDialog'

// jsdom can't decode or resize images, so the resize step returns a fixed picture.
vi.mock('../../lib/pictures', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/pictures')>()
  return { ...actual, squarePicture: vi.fn(async () => 'data:image/jpeg;base64,TOMATO') }
})

const GROUPS: UnitGroup[] = [
  { kind: 'mass', base_unit: 'g', units: ['g', 'kg'], factors: { g: '1', kg: '1000' } },
]

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

it('creates a new vendor with its delivery days before the ingredient', async () => {
  const fetchMock = vi.fn<typeof fetch>(async (input, init) => {
    const path = String(input)
    if (path === '/api/vendors' && init?.method === 'POST')
      return Response.json({ id: 'v1', name: 'Sysco' }, { status: 201 })
    if (path === '/api/vendors') return Response.json([])
    return Response.json(
      {
        id: 'lamb',
        name: 'Lamb',
        kind: 'mass',
        base_unit: 'g',
        vendor_id: 'v1',
        vendor_name: 'Sysco',
        pack_size: null,
        pack_price: null,
        unit_cost: null,
        is_active: true,
      },
      { status: 201 },
    )
  })
  vi.stubGlobal('fetch', fetchMock)
  const onCreated = vi.fn()
  render(
    <NewIngredientDialog name="Lamb" groups={GROUPS} onCreated={onCreated} onClose={vi.fn()} />,
  )

  fireEvent.change(screen.getByLabelText('Vendor (optional)'), { target: { value: '__new__' } })
  fireEvent.change(screen.getByLabelText('Vendor name'), { target: { value: 'Sysco' } })
  const create = screen.getByRole<HTMLButtonElement>('button', { name: 'Create ingredient' })
  // The vendors API needs at least one delivery day.
  expect(create.disabled).toBe(true)
  fireEvent.click(screen.getByLabelText('Tue'))
  fireEvent.click(screen.getByLabelText('Fri'))
  fireEvent.click(create)

  await waitFor(() => expect(onCreated).toHaveBeenCalled())
  const vendorCall = fetchMock.mock.calls.find(
    ([path, init]) => path === '/api/vendors' && init?.method === 'POST',
  )
  expect(JSON.parse(String(vendorCall?.[1]?.body))).toEqual({
    name: 'Sysco',
    delivery_weekdays: [1, 4],
  })
})

function emptyVendors() {
  vi.stubGlobal(
    'fetch',
    vi.fn<typeof fetch>(async (input, init) => {
      if (String(input) === '/api/vendors') return Response.json([])
      const body = JSON.parse(String(init?.body ?? '{}')) as { name?: string }
      return Response.json(
        {
          id: 'new',
          name: body.name ?? 'Tomatoes',
          kind: 'mass',
          base_unit: 'g',
          vendor_id: null,
          vendor_name: null,
          pack_size: null,
          pack_price: null,
          unit_cost: null,
          is_active: true,
        },
        { status: 201 },
      )
    }),
  )
}

it('shows the catalog picture for the name as it is typed', () => {
  emptyVendors()
  const { container } = render(
    <NewIngredientDialog name="tomato" groups={GROUPS} onCreated={vi.fn()} onClose={vi.fn()} />,
  )
  const tile = () => container.ownerDocument.querySelector('.new-ingredient-picture') as HTMLElement

  expect(tile().querySelector('svg')?.getAttribute('data-icon')).toBe('Cherries')
  expect(screen.getByText('Matched from the picture catalog')).toBeTruthy()

  fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Saffron' } })

  expect(tile().textContent).toBe('S')
  expect(screen.getByText('No match in the catalog')).toBeTruthy()
})

it('keeps an uploaded photo with the ingredient it creates', async () => {
  emptyVendors()
  const onCreated = vi.fn()
  render(
    <NewIngredientDialog name="Tomatoes" groups={GROUPS} onCreated={onCreated} onClose={vi.fn()} />,
  )
  const input = document.querySelector('.dialog input[type="file"]') as HTMLInputElement

  await act(async () => {
    fireEvent.change(input, {
      target: { files: [new File(['x'], 'tomato.jpg', { type: 'image/jpeg' })] },
    })
  })
  expect(screen.getByText('Your photo')).toBeTruthy()

  fireEvent.click(screen.getByRole('button', { name: 'Create ingredient' }))

  await waitFor(() => expect(onCreated).toHaveBeenCalled())
  expect(localStorage.getItem('powr.picture.ingredient.tomatoes')).toBe(
    'data:image/jpeg;base64,TOMATO',
  )
})
