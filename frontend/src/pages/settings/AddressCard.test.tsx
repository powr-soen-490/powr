// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Address, Country, Restaurant } from '../../api/restaurant'
import { ToastProvider } from '../../components/Toast'
import { Settings } from '../Settings'
import { AddressForm } from './AddressForm'

const GET = 'GET /api/restaurant'
const COUNTRIES = 'GET /api/restaurant/countries'
const SAVE = 'PUT /api/restaurant/address'
const fetchMock = vi.fn<typeof fetch>()

const countries: Country[] = [
  {
    code: 'US',
    name: 'United States',
    region_label: 'State',
    postal_label: 'ZIP code',
    regions: [
      { code: 'FL', name: 'Florida' },
      { code: 'NY', name: 'New York' },
    ],
  },
  {
    code: 'CA',
    name: 'Canada',
    region_label: 'Province or territory',
    postal_label: 'Postal code',
    regions: [{ code: 'QC', name: 'Quebec' }],
  },
]
const boca: Address = {
  address_line1: '123 Main Street',
  address_line2: null,
  city: 'Boca Raton',
  region: 'FL',
  postal_code: '33431',
  country: 'US',
}
const restaurant = (address: Address | null): Restaurant => ({
  id: 'r-1',
  name: 'Mykonos Grill',
  address,
  pos_connected: false,
})

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

// Answers each "METHOD url" with its queued replies; the last reply repeats.
function serve(routes: Record<string, Response[]>) {
  fetchMock.mockImplementation(async (input, init) => {
    const key = `${init?.method ?? 'GET'} ${String(input)}`
    const queue = routes[key]
    if (!queue?.length) throw new Error(`Unexpected request: ${key}`)
    return (queue.length > 1 ? queue.shift()! : queue[0]).clone()
  })
}

function sentBody(key: string): unknown {
  const call = fetchMock.mock.calls.find(
    ([input, init]) => `${init?.method ?? 'GET'} ${String(input)}` === key,
  )
  return JSON.parse(String(call?.[1]?.body))
}

function addressCard() {
  return screen.getByRole('region', { name: 'Delivery address' })
}

function user(role: string) {
  return {
    user_id: 'u-1',
    restaurant_id: 'r-1',
    restaurant_name: 'Mykonos Grill',
    email: 'john@example.com',
    role,
  }
}

function input(label: string) {
  return screen.getByLabelText<HTMLInputElement | HTMLSelectElement>(label)
}

function type(label: string, value: string) {
  fireEvent.change(input(label), { target: { value } })
}

async function show(onCancel = vi.fn(), onSaved = vi.fn()) {
  render(
    <ToastProvider>
      <AddressForm onCancel={onCancel} onSaved={onSaved} />
    </ToastProvider>,
  )
  await screen.findByLabelText('Street address')
}

describe('Delivery address', () => {
  beforeEach(() => {
    fetchMock.mockReset()
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('enters a first address and shows it the way the server saved it', async () => {
    serve({
      [GET]: [json(restaurant(null))],
      [COUNTRIES]: [json(countries)],
      [SAVE]: [json(restaurant({ ...boca, postal_code: '33431' }))],
    })
    await show()
    expect(input('Country').value).toBe('US')
    expect(screen.getByLabelText('ZIP code')).not.toBeNull()

    type('Street address', '123 Main Street')
    type('City', 'Boca Raton')
    type('State', 'FL')
    type('ZIP code', '33431-1234')
    fireEvent.click(screen.getByRole('button', { name: 'Save address' }))

    await screen.findByText('Address saved')
    expect(sentBody(SAVE)).toEqual({ ...boca, postal_code: '33431-1234' })
    expect(input('ZIP code').value).toBe('33431')
  })

  it('shows the saved address and switches labels with the country', async () => {
    serve({ [GET]: [json(restaurant(boca))], [COUNTRIES]: [json(countries)] })
    await show()
    expect(input('City').value).toBe('Boca Raton')
    expect(input('State').value).toBe('FL')

    type('Country', 'CA')
    // The state is cleared: Florida is not a Canadian province
    expect(input('Province or territory').value).toBe('')
    expect(screen.getByLabelText('Postal code')).not.toBeNull()
    expect(screen.getByRole('option', { name: 'Quebec' })).not.toBeNull()
  })

  it('names every missing field without calling the server', async () => {
    serve({ [GET]: [json(restaurant(null))], [COUNTRIES]: [json(countries)] })
    await show()
    fireEvent.click(screen.getByRole('button', { name: 'Save address' }))

    expect(await screen.findByText('Enter the street address.')).not.toBeNull()
    expect(screen.getByText('Enter the city.')).not.toBeNull()
    expect(screen.getByText('Choose one from the list.')).not.toBeNull()
    expect(screen.getByText('Enter the postal code.')).not.toBeNull()
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'PUT')).toBe(false)
  })

  it('shows a server error under the field it is about', async () => {
    serve({
      [GET]: [json(restaurant(boca))],
      [COUNTRIES]: [json(countries)],
      [SAVE]: [json({ detail: 'postal_code: Enter a 5-digit ZIP code, like 33431.' }, 422)],
    })
    await show()
    type('ZIP code', '3343')
    fireEvent.click(screen.getByRole('button', { name: 'Save address' }))

    expect(await screen.findByText('Enter a 5-digit ZIP code, like 33431.')).not.toBeNull()
    expect(input('ZIP code').getAttribute('aria-invalid')).toBe('true')
  })

  it('hides the form when the address cannot be loaded, and tries again', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))
    render(
      <ToastProvider>
        <AddressForm onCancel={vi.fn()} onSaved={vi.fn()} />
      </ToastProvider>,
    )
    expect(
      await screen.findByText(/Couldn't load your address\. Could not reach the server/),
    ).not.toBeNull()
    // An empty form here could be saved over the real address the user cannot see
    expect(screen.queryByLabelText('Street address')).toBeNull()
    expect(screen.queryByRole('button', { name: 'Save address' })).toBeNull()

    serve({ [GET]: [json(restaurant(boca))], [COUNTRIES]: [json(countries)] })
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect((await screen.findByLabelText<HTMLInputElement>('Street address')).value).toBe(
      '123 Main Street',
    )
  })

  it('closes the form with Cancel', async () => {
    serve({ [GET]: [json(restaurant(boca))], [COUNTRIES]: [json(countries)] })
    const onCancel = vi.fn()
    await show(onCancel)
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(onCancel).toHaveBeenCalledOnce()
  })

  it('opens the form inside the Delivery address card and shows the saved address after Save', async () => {
    serve({
      [GET]: [json(restaurant(null))],
      [COUNTRIES]: [json(countries)],
      [SAVE]: [json(restaurant(boca))],
    })
    render(
      <ToastProvider>
        <Settings user={user('owner')} />
      </ToastProvider>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Add address' }))
    await within(addressCard()).findByLabelText('Street address')
    expect(screen.queryByRole('button', { name: 'Add address' })).toBeNull()

    type('Street address', '123 Main Street')
    type('City', 'Boca Raton')
    type('State', 'FL')
    type('ZIP code', '33431')
    fireEvent.click(screen.getByRole('button', { name: 'Save address' }))

    await waitFor(() =>
      expect(
        within(addressCard()).getByText(/123 Main Street, Boca Raton, FL 33431/),
      ).not.toBeNull(),
    )
    expect(within(addressCard()).getByText('Saved')).not.toBeNull()
    await waitFor(() => expect(screen.queryByLabelText('Street address')).toBeNull())
    expect(screen.getByRole('button', { name: 'Edit address' })).not.toBeNull()
  })

  it('opens the form at once when a link asks for the restaurant details', async () => {
    serve({ [GET]: [json(restaurant(boca))], [COUNTRIES]: [json(countries)] })
    render(
      <ToastProvider>
        <Settings user={user('owner')} initialView="restaurant" />
      </ToastProvider>,
    )
    expect(
      (await within(addressCard()).findByLabelText<HTMLInputElement>('Street address')).value,
    ).toBe('123 Main Street')
  })

  it('asks for the address in Settings when there is none', async () => {
    serve({ [GET]: [json(restaurant(null))], [COUNTRIES]: [json(countries)] })
    render(
      <ToastProvider>
        <Settings user={user('owner')} />
      </ToastProvider>,
    )
    await waitFor(() => expect(screen.getByRole('button', { name: 'Add address' })).not.toBeNull())
    expect(within(addressCard()).getByText('Not added')).not.toBeNull()
  })

  it('lets only the owner change the address in Settings', async () => {
    serve({ [GET]: [json(restaurant(boca))], [COUNTRIES]: [json(countries)] })
    render(
      <ToastProvider>
        <Settings user={user('kitchen_manager')} />
      </ToastProvider>,
    )
    await waitFor(() => expect(screen.getByText(/Boca Raton, FL 33431/)).not.toBeNull())
    expect(screen.queryByRole('button', { name: 'Edit address' })).toBeNull()
    expect(screen.getByText(/Only the owner can change it/)).not.toBeNull()
  })

  it('does not mistake a failed load for a missing address in Settings', async () => {
    serve({ [GET]: [json({ detail: 'Could not reach the restaurant details. Try again.' }, 500)] })
    render(
      <ToastProvider>
        <Settings user={user('owner')} />
      </ToastProvider>,
    )
    expect(await screen.findByText(/Couldn't load the address/)).not.toBeNull()
    expect(within(addressCard()).queryByText('Not added')).toBeNull()
    expect(screen.queryByRole('button', { name: 'Add address' })).toBeNull()
  })
})
