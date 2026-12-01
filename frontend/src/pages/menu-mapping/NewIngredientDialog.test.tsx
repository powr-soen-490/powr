// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import type { UnitGroup } from '../../api/recipes'
import { NewIngredientDialog } from './NewIngredientDialog'

const GROUPS: UnitGroup[] = [{ kind: 'mass', base_unit: 'g', units: ['g', 'kg'], factors: { g: '1', kg: '1000' } }]

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

it('creates a new vendor with its delivery days before the ingredient', async () => {
  const fetchMock = vi.fn<typeof fetch>(async (input, init) => {
    const path = String(input)
    if (path === '/api/vendors' && init?.method === 'POST') return Response.json({ id: 'v1', name: 'Sysco' }, { status: 201 })
    if (path === '/api/vendors') return Response.json([])
    return Response.json({
      id: 'lamb', name: 'Lamb', kind: 'mass', base_unit: 'g', vendor_id: 'v1', vendor_name: 'Sysco',
      pack_size: null, pack_price: null, unit_cost: null, is_active: true,
    }, { status: 201 })
  })
  vi.stubGlobal('fetch', fetchMock)
  const onCreated = vi.fn()
  render(<NewIngredientDialog name="Lamb" groups={GROUPS} onCreated={onCreated} onClose={vi.fn()} />)

  fireEvent.change(screen.getByLabelText('Vendor (optional)'), { target: { value: '__new__' } })
  fireEvent.change(screen.getByLabelText('Vendor name'), { target: { value: 'Sysco' } })
  const create = screen.getByRole<HTMLButtonElement>('button', { name: 'Create ingredient' })
  // The vendors API needs at least one delivery day.
  expect(create.disabled).toBe(true)
  fireEvent.click(screen.getByLabelText('Tue'))
  fireEvent.click(screen.getByLabelText('Fri'))
  fireEvent.click(create)

  await waitFor(() => expect(onCreated).toHaveBeenCalled())
  const vendorCall = fetchMock.mock.calls.find(([path, init]) => path === '/api/vendors' && init?.method === 'POST')
  expect(JSON.parse(String(vendorCall?.[1]?.body))).toEqual({ name: 'Sysco', delivery_weekdays: [1, 4] })
})
