// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ApiVendor } from '../../api/vendors'
import { ToastProvider } from '../../components/Toast'
import { MockDataProvider } from '../../mocks/MockDataProvider'
import { Inventory } from '../Inventory'
import { ApiVendorDialog } from './ApiVendorDialog'

const fetchMock = vi.fn<typeof fetch>()

const copied: ApiVendor = {
  id: '5b0f8a8e-1c2d-4e5f-8a9b-0c1d2e3f4a5b',
  restaurant_id: 'r-1',
  name: 'Aegean Imports Wholesale',
  contact_email: 'orders@aegeanimports.example',
  contact_phone: '(954) 555-0163',
  delivery_weekdays: [0, 2, 4],
  order_cutoff_time: null, // never copied from the marketplace
  order_minimum_amount: '250.00',
  source: 'marketplace',
  marketplace_vendor_id: 'm-aegean',
}
const SAVE = `PUT /api/vendors/${copied.id}`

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

function saved(): unknown {
  const call = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT')
  return call ? JSON.parse(String(call[1]?.body)) : undefined
}

describe('ApiVendorDialog', () => {
  beforeEach(() => {
    fetchMock.mockReset()
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('saves the cutoff time a marketplace vendor was missing', async () => {
    serve({ [SAVE]: () => json({ ...copied, order_cutoff_time: '14:00' }) })
    const onSaved = vi.fn()
    render(<ApiVendorDialog vendor={copied} onSaved={onSaved} onClose={vi.fn()} />)
    expect(screen.getByText(/Add the order minimum and cutoff time/)).not.toBeNull()
    expect(screen.getByLabelText<HTMLInputElement>('Wed').checked).toBe(true)

    fireEvent.change(screen.getByLabelText('Order cutoff time'), { target: { value: '14:00' } })
    fireEvent.click(screen.getByLabelText('Sat'))
    fireEvent.click(screen.getByRole('button', { name: 'Save vendor' }))

    await vi.waitFor(() => expect(onSaved).toHaveBeenCalled())
    expect(saved()).toEqual({
      name: 'Aegean Imports Wholesale',
      contact_phone: '(954) 555-0163',
      contact_email: 'orders@aegeanimports.example',
      delivery_weekdays: [0, 2, 4, 5],
      order_cutoff_time: '14:00',
      order_minimum_amount: '250.00',
    })
  })

  it('names each mistake and does not save', () => {
    serve({})
    render(<ApiVendorDialog vendor={copied} onSaved={vi.fn()} onClose={vi.fn()} />)
    fireEvent.change(screen.getByLabelText('Order cutoff time'), { target: { value: '2pm' } })
    fireEvent.change(screen.getByLabelText('Order minimum'), { target: { value: '-5' } })
    for (const day of ['Mon', 'Wed', 'Fri']) fireEvent.click(screen.getByLabelText(day))
    fireEvent.click(screen.getByRole('button', { name: 'Save vendor' }))

    expect(screen.getByText('Enter a time like 14:00.')).not.toBeNull()
    expect(screen.getByText('Enter an amount like 250 or 250.00.')).not.toBeNull()
    expect(screen.getByText('Choose at least one delivery day.')).not.toBeNull()
    expect(saved()).toBeUndefined()
  })
})

describe('My vendors', () => {
  beforeEach(() => {
    fetchMock.mockReset()
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('marks marketplace vendors that need details, and edits them on the server', async () => {
    let vendor = copied
    serve({
      'GET /api/vendors': () => json([vendor]),
      [SAVE]: () => {
        vendor = { ...copied, order_cutoff_time: '14:00' }
        return json(vendor)
      },
    })
    render(
      <MockDataProvider>
        <ToastProvider>
          <Inventory />
        </ToastProvider>
      </MockDataProvider>,
    )

    const card = (await screen.findByRole('heading', { name: 'Aegean Imports Wholesale' })).closest(
      'article',
    )!
    expect(within(card).getByText('Marketplace')).not.toBeNull()
    expect(within(card).getByText('Needs details')).not.toBeNull()

    fireEvent.click(within(card).getByRole('button', { name: 'Edit' }))
    fireEvent.change(screen.getByLabelText('Order cutoff time'), { target: { value: '14:00' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save vendor' }))

    expect(await screen.findByText('Aegean Imports Wholesale saved')).not.toBeNull()
    await vi.waitFor(() => expect(within(card).queryByText('Needs details')).toBeNull())
    expect(within(card).getByText('Marketplace')).not.toBeNull()
  })
})
