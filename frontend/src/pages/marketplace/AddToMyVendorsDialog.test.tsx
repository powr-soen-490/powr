// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { MarketplaceProduct, MarketplaceVendor } from '../../api/marketplace'
import type { Ingredient } from '../../api/recipes'
import { AddToMyVendorsDialog, NEW_INGREDIENT } from './AddToMyVendorsDialog'

const fetchMock = vi.fn<typeof fetch>()

function product(
  id: string,
  name: string,
  kind: MarketplaceProduct['kind'],
  unit: string,
): MarketplaceProduct {
  return {
    id,
    ingredient_name: name,
    product_name: `Aegean ${name.toLowerCase()}`,
    kind,
    unit,
    pack_description: 'Pack',
    pack_size_base_unit: '1000',
    price_per_pack: '10.00',
    price_per_unit: '10.00',
    price_source: 'Sample data',
    price_updated_at: '2026-11-28T12:00:00Z',
    is_stale: false,
  }
}

const aegean: MarketplaceVendor = {
  id: 'm-aegean',
  name: 'Aegean Imports Wholesale',
  description: null,
  contact_email: null,
  contact_phone: null,
  city: 'Fort Lauderdale',
  region: 'FL',
  delivery_weekdays: [0, 2, 4],
  order_minimum_amount: '250.00',
  my_vendor_id: null,
  products: [
    product('p-feta', 'Feta', 'mass', 'kg'),
    product('p-oil', 'Olive oil', 'volume', 'L'),
    product('p-pita', 'Pita', 'count', 'each'),
  ],
}

function ingredient(id: string, name: string, kind: Ingredient['kind']): Ingredient {
  return {
    id,
    name,
    kind,
    base_unit: { mass: 'g', volume: 'ml', count: 'each' }[kind],
    vendor_id: null,
    vendor_name: null,
    pack_size: null,
    pack_price: null,
    unit_cost: null,
    is_active: true,
  }
}

// "Olive oil" is weighed here, so it does not match the vendor's oil, which is sold by volume
const mine = [
  ingredient('i-feta', 'feta', 'mass'),
  ingredient('i-oil', 'Olive oil', 'mass'),
  ingredient('i-pita', 'Pita', 'count'),
]

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function serve(routes: Record<string, Response>) {
  fetchMock.mockImplementation(async (input, init) => {
    const key = `${init?.method ?? 'GET'} ${String(input)}`
    if (key === 'GET /api/ingredients?q=' || key === MATCHES) return json(mine)
    const reply = routes[key]
    if (!reply) throw new Error(`Unexpected request: ${key}`)
    return reply.clone()
  })
}

function sent(key: string): unknown {
  const call = fetchMock.mock.calls.find(
    ([input, init]) => `${init?.method ?? 'GET'} ${String(input)}` === key,
  )
  return JSON.parse(String(call?.[1]?.body))
}

function rowOf(productName: string) {
  return screen.getByText(productName).closest('li')!
}

const ADD = 'POST /api/marketplace/vendors/m-aegean/add'
const MATCHES = 'GET /api/marketplace/vendors/m-aegean/my-ingredients'
const RESULT = {
  vendor: { id: 'v-1', name: 'Aegean Imports Wholesale' },
  created_vendor: true,
  added_items: [],
  already_added_product_ids: [],
}

async function open(props: Partial<Parameters<typeof AddToMyVendorsDialog>[0]> = {}) {
  const onAdded = vi.fn()
  render(<AddToMyVendorsDialog vendor={aegean} onClose={vi.fn()} onAdded={onAdded} {...props} />)
  await screen.findByRole('button', { name: 'Select all' })
  return onAdded
}

describe('AddToMyVendorsDialog', () => {
  beforeEach(() => {
    fetchMock.mockReset()
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('opens from a comparison row with that product chosen and its ingredient matched', async () => {
    serve({ [ADD]: json(RESULT) })
    const onAdded = await open({ preselectProductId: 'p-feta' })

    expect(screen.getByText('1 of 3 selected')).not.toBeNull()
    // Two requests load the ingredients, however many products the vendor sells
    const gets = fetchMock.mock.calls
      .filter(([, init]) => (init?.method ?? 'GET') === 'GET')
      .map(([input]) => String(input))
    expect(gets).toEqual([
      '/api/ingredients?q=',
      '/api/marketplace/vendors/m-aegean/my-ingredients',
    ])
    // Same name in other capitals, and both measured by weight
    expect(screen.getByLabelText<HTMLSelectElement>('My ingredient for Aegean feta').value).toBe(
      'i-feta',
    )
    fireEvent.click(screen.getByRole('button', { name: 'Add 1 product' }))

    await vi.waitFor(() => expect(onAdded).toHaveBeenCalledWith(RESULT))
    expect(sent(ADD)).toEqual({
      products: [{ marketplace_product_id: 'p-feta', ingredient_id: 'i-feta' }],
    })
  })

  it('selects all, asks for a missing ingredient and leaves a new one to the add', async () => {
    serve({ [ADD]: json(RESULT) })
    const onAdded = await open()
    fireEvent.click(screen.getByRole('button', { name: 'Select all' }))
    expect(screen.getByText('3 of 3 selected')).not.toBeNull()

    // The weighed "Olive oil" is not offered for oil sold by volume
    const oil = screen.getByLabelText<HTMLSelectElement>('My ingredient for Aegean olive oil')
    expect(oil.value).toBe('')
    expect(within(oil).queryByRole('option', { name: 'Olive oil' })).toBeNull()
    expect(
      within(rowOf('Aegean olive oil')).getByText('Choose an ingredient measured by volume'),
    ).not.toBeNull()
    expect(screen.getByRole('button', { name: 'Add 3 products' }).hasAttribute('disabled')).toBe(
      true,
    )

    fireEvent.change(oil, { target: { value: NEW_INGREDIENT } })
    fireEvent.click(screen.getByRole('button', { name: 'Add 3 products' }))

    await vi.waitFor(() => expect(onAdded).toHaveBeenCalled())
    // The backend adds the new ingredient in the same transaction as the vendor (#186 review),
    // so nothing is created before the add
    const posts = fetchMock.mock.calls
      .filter(([, init]) => init?.method === 'POST')
      .map(([input]) => String(input))
    expect(posts).toEqual(['/api/marketplace/vendors/m-aegean/add'])
    expect(sent(ADD)).toEqual({
      products: [
        { marketplace_product_id: 'p-feta', ingredient_id: 'i-feta' },
        { marketplace_product_id: 'p-oil' },
        { marketplace_product_id: 'p-pita', ingredient_id: 'i-pita' },
      ],
    })
  })

  it('deselects all', async () => {
    serve({})
    await open({ preselectProductId: 'p-feta' })
    fireEvent.click(screen.getByRole('button', { name: 'Deselect all' }))
    expect(screen.getByText('0 of 3 selected')).not.toBeNull()
    expect(screen.getByRole('button', { name: 'Add 0 products' }).hasAttribute('disabled')).toBe(
      true,
    )
  })

  it('marks products that are already in my copy of the vendor', async () => {
    serve({
      'GET /api/vendors/v-1/items': json([{ id: 'item-1', marketplace_product_id: 'p-feta' }]),
    })
    await open({ vendor: { ...aegean, my_vendor_id: 'v-1' } })

    const feta = rowOf('Aegean feta')
    expect(within(feta).getByText('Already added')).not.toBeNull()
    expect(within(feta).getByRole<HTMLInputElement>('checkbox').disabled).toBe(true)
    fireEvent.click(screen.getByRole('button', { name: 'Select all' }))
    expect(screen.getByText('2 of 2 selected')).not.toBeNull()
  })

  it('shows why the server refused', async () => {
    serve({
      [ADD]: json({ detail: 'Aegean Imports Wholesale already has a product for Feta.' }, 409),
    })
    await open({ preselectProductId: 'p-feta' })
    fireEvent.click(screen.getByRole('button', { name: 'Add 1 product' }))
    expect(await screen.findByRole('alert')).toHaveProperty(
      'textContent',
      'Aegean Imports Wholesale already has a product for Feta.',
    )
  })
})
