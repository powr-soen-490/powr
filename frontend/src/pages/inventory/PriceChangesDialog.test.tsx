// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { PriceChange } from '../../api/marketplace'
import type { ApiVendor } from '../../api/vendors'
import { ToastProvider } from '../../components/Toast'
import { MockDataProvider } from '../../mocks/MockDataProvider'
import { Inventory } from '../Inventory'
import { PriceChangesDialog } from './PriceChangesDialog'

const fetchMock = vi.fn<typeof fetch>()
const UPDATE = 'POST /api/marketplace/price-changes/update'
const DISMISS = 'POST /api/marketplace/price-changes/dismiss'

const aegean: ApiVendor = {
  id: '5b0f8a8e-1c2d-4e5f-8a9b-0c1d2e3f4a5b',
  restaurant_id: 'r-1',
  name: 'Aegean Imports Wholesale',
  contact_email: null,
  contact_phone: null,
  delivery_weekdays: [0, 2, 4],
  order_cutoff_time: '14:00',
  order_minimum_amount: '250.00',
  source: 'marketplace',
  marketplace_vendor_id: 'm-aegean',
}

function change(id: string, product: string, changes: Partial<PriceChange> = {}): PriceChange {
  return {
    vendor_item_id: id,
    vendor_id: aegean.id,
    vendor_name: aegean.name,
    product_name: product,
    kind: 'mass',
    pack_description: '2 kg tub',
    my_pack_size_base_unit: '2000',
    my_price_per_pack: '27.80',
    marketplace_pack_description: '2 kg tub',
    marketplace_pack_size_base_unit: '2000',
    previous_marketplace_price: '27.80',
    marketplace_price_per_pack: '30.00',
    price_source: 'Sample data',
    price_updated_at: '2026-11-30T12:00:00Z',
    can_update: true,
    update_refused_reason: null,
    ...changes,
  }
}

const feta = change('item-feta', 'Greek PDO feta')
const pita = change('item-pita', 'Greek-style pita', {
  kind: 'count',
  pack_description: 'Pack of 24',
  my_pack_size_base_unit: '24',
  marketplace_pack_size_base_unit: '30',
  marketplace_pack_description: 'Pack of 30',
  my_price_per_pack: '8.40',
  previous_marketplace_price: '8.40',
  marketplace_price_per_pack: '10.20',
})

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function serve(routes: Record<string, () => Response>) {
  fetchMock.mockImplementation(async (input, init) => {
    const key = `${init?.method ?? 'GET'} ${String(input)}`
    const reply = routes[key]
    if (!reply) throw new Error(`Unexpected request: ${key}`)
    return reply()
  })
}

function sent(key: string): unknown[] {
  return fetchMock.mock.calls
    .filter(([input, init]) => `${init?.method ?? 'GET'} ${String(input)}` === key)
    .map(([, init]) => JSON.parse(String(init?.body)))
}

describe('PriceChangesDialog', () => {
  beforeEach(() => {
    fetchMock.mockReset()
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('shows what changed, including a new pack, next to my own price', () => {
    serve({})
    render(
      <PriceChangesDialog
        vendorName={aegean.name}
        changes={[feta, pita]}
        onReviewed={vi.fn()}
        onClose={vi.fn()}
      />,
    )
    const row = screen.getByText('Greek-style pita').closest('li')!
    expect(row.textContent).toContain(
      'Marketplace price went from $8.40 to $10.20 for Pack of 30 (was Pack of 24) = $0.34 / each',
    )
    // Packs differ, so the price per each is what compares them: $8.40 / 24 = $0.35
    expect(row.textContent).toContain('Your price: $8.40 for Pack of 24 = $0.35 / each')
    const fetaRow = screen.getByText('Greek PDO feta').closest('li')!
    expect(fetaRow.textContent).toContain('= $15.00 / kg')
    expect(fetaRow.textContent).toContain('= $13.90 / kg')
  })

  it('only keeps the price of a product now sold another way', async () => {
    serve({ [UPDATE]: () => json({ updated_count: 1 }) })
    const reason =
      'Greek PDO feta is now sold by count, but your ingredient is measured by weight. Keep your price instead.'
    const byCount = change('item-feta', 'Greek PDO feta', {
      kind: 'count',
      marketplace_pack_size_base_unit: '12',
      can_update: false,
      update_refused_reason: reason,
    })
    render(
      <PriceChangesDialog
        vendorName={aegean.name}
        changes={[byCount, pita]}
        onReviewed={vi.fn()}
        onClose={vi.fn()}
      />,
    )
    expect(screen.getByText(reason)).not.toBeNull()
    expect(
      screen.getByRole('button', { name: 'Update Greek PDO feta' }).hasAttribute('disabled'),
    ).toBe(true)
    // Update all leaves it out
    fireEvent.click(screen.getByRole('button', { name: 'Update all' }))
    await vi.waitFor(() => expect(sent(UPDATE)).toEqual([{ vendor_item_ids: ['item-pita'] }]))
  })

  it('updates one item, or keeps my price for it', async () => {
    serve({
      [UPDATE]: () => json({ updated_count: 1 }),
      [DISMISS]: () => json({ updated_count: 1 }),
    })
    const onReviewed = vi.fn()
    render(
      <PriceChangesDialog
        vendorName={aegean.name}
        changes={[feta, pita]}
        onReviewed={onReviewed}
        onClose={vi.fn()}
      />,
    )

    fireEvent.click(screen.getByRole('button', { name: 'Update Greek PDO feta' }))
    await vi.waitFor(() => expect(onReviewed).toHaveBeenCalledWith('1 price updated', false))
    fireEvent.click(screen.getByRole('button', { name: 'Keep my price for Greek-style pita' }))
    await vi.waitFor(() =>
      expect(onReviewed).toHaveBeenLastCalledWith('Your price was kept', false),
    )
    expect(sent(UPDATE)).toEqual([{ vendor_item_ids: ['item-feta'] }])
    expect(sent(DISMISS)).toEqual([{ vendor_item_ids: ['item-pita'] }])
  })

  it('shows why a review failed', async () => {
    serve({
      [UPDATE]: () =>
        json({ detail: 'This price change was already reviewed. Refresh the list.' }, 404),
    })
    render(
      <PriceChangesDialog
        vendorName={aegean.name}
        changes={[feta]}
        onReviewed={vi.fn()}
        onClose={vi.fn()}
      />,
    )
    fireEvent.click(screen.getByRole('button', { name: 'Update all' }))
    expect((await screen.findByRole('alert')).textContent).toBe(
      'This price change was already reviewed. Refresh the list.',
    )
  })
})

describe('Price changes on My vendors', () => {
  beforeEach(() => {
    fetchMock.mockReset()
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('counts the changes on the vendor card and clears them with Update all', async () => {
    let pending = [feta, pita]
    serve({
      'GET /api/vendors': () => json([aegean]),
      'GET /api/marketplace/price-changes': () => json(pending),
      [UPDATE]: () => {
        pending = []
        return json({ updated_count: 2 })
      },
    })
    render(
      <MockDataProvider>
        <ToastProvider>
          <Inventory />
        </ToastProvider>
      </MockDataProvider>,
    )

    const card = (await screen.findByRole('heading', { name: aegean.name })).closest('article')!
    expect(await within(card).findByText('2 prices changed in the marketplace')).not.toBeNull()
    fireEvent.click(
      within(card).getByRole('button', { name: `Review price changes for ${aegean.name}` }),
    )
    const dialog = screen.getByRole('dialog', {
      name: `Marketplace prices changed for ${aegean.name}`,
    })

    fireEvent.click(within(dialog).getByRole('button', { name: 'Update all' }))
    expect(await screen.findByText('2 prices updated')).not.toBeNull()
    expect(sent(UPDATE)).toEqual([{ vendor_item_ids: ['item-feta', 'item-pita'] }])
    await vi.waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    await vi.waitFor(() =>
      expect(within(card).queryByText(/changed in the marketplace/)).toBeNull(),
    )
  })
})
