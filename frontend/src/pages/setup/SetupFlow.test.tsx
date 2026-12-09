// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useState } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router'
import type { AuthUser } from '../../api/auth'
import { FeatureFlagsProvider } from '../../providers/FeatureFlagsProvider'
import { SetupFlow } from './SetupFlow'

const OWNER: AuthUser = {
  user_id: 'user-1',
  restaurant_id: 'restaurant-1',
  restaurant_name: 'Mykonos Grill',
  email: 'maria@example.com',
  role: 'owner',
  first_name: 'Maria',
}

// Just signed up: no restaurant, so no role in one either.
const NEW_ACCOUNT: AuthUser = { ...OWNER, restaurant_id: null, restaurant_name: null, role: null }

const ADDRESS = {
  address_line1: '1 Main St',
  address_line2: null,
  city: 'Boca Raton',
  region: 'FL',
  postal_code: '33431',
  country: 'US',
}

// A restaurant's server: nothing set up by default; each option sets one step as done.
function server({ toast = false, address = false, vendors = false } = {}) {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input)
    const method = init?.method ?? 'GET'
    if (url.endsWith('/api/pos/toast/connection')) {
      return Promise.resolve(
        toast
          ? Response.json({ location_id: 'l1', location_name: 'Main' })
          : new Response(null, { status: 404 }),
      )
    }
    if (url.endsWith('/api/restaurant')) {
      return Promise.resolve(
        Response.json({
          id: 'restaurant-1',
          name: 'Mykonos Grill',
          address: address ? ADDRESS : null,
          pos_connected: toast,
        }),
      )
    }
    if (url.endsWith('/api/restaurants') && method === 'POST') {
      return Promise.resolve(
        Response.json(
          { id: 'restaurant-1', name: 'Mykonos Grill', address: null, pos_connected: false },
          { status: 201 },
        ),
      )
    }
    if (url.endsWith('/api/auth/current-restaurant')) return Promise.resolve(Response.json(OWNER))
    if (url.endsWith('/api/auth/logout'))
      return Promise.resolve(Response.json({ message: 'Logged out successfully.' }))
    if (url.endsWith('/api/restaurant/countries')) {
      return Promise.resolve(
        Response.json([
          {
            code: 'US',
            name: 'United States',
            region_label: 'State',
            postal_label: 'ZIP code',
            regions: [{ code: 'FL', name: 'Florida' }],
          },
        ]),
      )
    }
    if (url.endsWith('/api/vendors') && method === 'POST') {
      return Promise.resolve(Response.json({ id: 'v1', name: 'Costco' }, { status: 201 }))
    }
    if (url.endsWith('/api/vendors'))
      return Promise.resolve(Response.json(vendors ? [{ id: 'v1', name: 'Costco' }] : []))
    return Promise.resolve(new Response(null, { status: 404 }))
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

// The flow as App mounts it: adding the restaurant hands App the user with it.
function renderFlow(state: unknown = null, user: AuthUser = OWNER) {
  const onLoggedOut = vi.fn()
  function Flow() {
    const [current, setCurrent] = useState(user)
    return <SetupFlow user={current} onUserChange={setCurrent} onLoggedOut={onLoggedOut} />
  }
  render(
    <MemoryRouter initialEntries={[{ pathname: '/setup', state }]}>
      <FeatureFlagsProvider>
        <Routes>
          <Route path="/setup" element={<Flow />} />
          <Route path="/app" element={<p>Dashboard</p>} />
        </Routes>
      </FeatureFlagsProvider>
    </MemoryRouter>,
  )
  return { onLoggedOut }
}

function panelStep(title: string) {
  const steps = within(screen.getByRole('list', { name: 'Set-up steps' })).getAllByRole('listitem')
  const step = steps.find((item) => item.querySelector('strong')?.textContent === title)
  if (!step) throw new Error(`No step ${title}`)
  return step
}

const finished = () => localStorage.getItem('powr.setupFinished.user-1')

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('SetupFlow', () => {
  it('walks a new account through adding its restaurant and each step, then on to the dashboard', async () => {
    const fetchMock = server()
    renderFlow(null, NEW_ACCOUNT)

    expect(
      await screen.findByRole('heading', { name: 'What’s your restaurant called?' }),
    ).toBeTruthy()
    expect(panelStep('Add your restaurant').getAttribute('aria-current')).toBe('step')
    // Nothing works without the restaurant, so it can't wait.
    expect(screen.queryByRole('button', { name: 'Skip setup for now' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Do this later' })).toBeNull()
    fireEvent.change(screen.getByLabelText('Restaurant name'), {
      target: { value: ' Mykonos Grill ' },
    })
    fireEvent.change(screen.getByLabelText('Time zone'), { target: { value: 'America/Toronto' } })
    fireEvent.change(screen.getByLabelText('Currency'), { target: { value: 'CAD' } })
    fireEvent.click(screen.getByRole('button', { name: 'Add restaurant' }))

    // Each step's form slides in once the last one has slid out.
    expect(await screen.findByLabelText('Client ID')).toBeTruthy()
    const created = fetchMock.mock.calls.find(([url]) => String(url).endsWith('/api/restaurants'))
    expect(JSON.parse(String(created?.[1]?.body))).toEqual({
      name: 'Mykonos Grill',
      time_zone: 'America/Toronto',
      currency: 'CAD',
    })
    const switched = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith('/api/auth/current-restaurant'),
    )
    expect(JSON.parse(String(switched?.[1]?.body))).toEqual({ restaurant_id: 'restaurant-1' })
    // With the restaurant added, the rest can wait.
    expect(screen.getByRole('button', { name: 'Skip setup for now' })).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Do this later' }))

    expect(await screen.findByRole('heading', { name: 'Where do deliveries go?' })).toBeTruthy()
    expect(
      within(panelStep('Connect Toast')).getByText('Skipped · you can do it later'),
    ).toBeTruthy()
    expect(await screen.findByLabelText('Street address')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Do this later' }))

    expect(await screen.findByRole('heading', { name: 'Add a vendor' })).toBeTruthy()
    fireEvent.change(await screen.findByLabelText('Vendor name'), { target: { value: 'Costco' } })
    fireEvent.click(screen.getByRole('button', { name: 'Thu' }))
    fireEvent.click(screen.getByRole('button', { name: 'Mon' }))
    fireEvent.click(screen.getByRole('button', { name: 'Add vendor' }))

    expect(await screen.findByRole('heading', { name: 'You’re set for now' })).toBeTruthy()
    const create = fetchMock.mock.calls.find(
      ([url, init]) => String(url).endsWith('/api/vendors') && init?.method === 'POST',
    )
    expect(JSON.parse(String(create?.[1]?.body))).toEqual({
      name: 'Costco',
      delivery_weekdays: [0, 3],
    })
    expect(await screen.findByText('Your restaurant is added')).toBeTruthy()
    expect(screen.getByText('Your first vendor is added')).toBeTruthy()
    expect(screen.getAllByText('Later, from Home')).toHaveLength(2)
    expect(finished()).toBeNull()

    fireEvent.click(screen.getByRole('button', { name: 'Go to your dashboard' }))
    expect(await screen.findByText('Dashboard')).toBeTruthy()
    expect(finished()).toBe('1')
  })

  it('asks for the restaurant’s name before adding it', async () => {
    const fetchMock = server()
    renderFlow(null, NEW_ACCOUNT)

    fireEvent.click(await screen.findByRole('button', { name: 'Add restaurant' }))
    expect(screen.getByText('Enter your restaurant’s name.')).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'What’s your restaurant called?' })).toBeTruthy()
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith('/api/restaurants'))).toBe(
      false,
    )
  })

  it('lets a new account log out instead of adding a restaurant', async () => {
    server()
    const { onLoggedOut } = renderFlow(null, NEW_ACCOUNT)

    fireEvent.click(await screen.findByRole('button', { name: 'Log out' }))
    await waitFor(() => expect(onLoggedOut).toHaveBeenCalledTimes(1))
  })

  it('asks for a delivery day before adding a vendor', async () => {
    server()
    renderFlow({ step: 'vendors' })

    fireEvent.change(await screen.findByLabelText('Vendor name'), { target: { value: 'Costco' } })
    fireEvent.click(screen.getByRole('button', { name: 'Add vendor' }))
    expect(screen.getByText('Pick at least one day they deliver.')).toBeTruthy()
  })

  it('starts at the first step left, with the ones already done ticked', async () => {
    server({ toast: true })
    renderFlow()

    expect(await screen.findByRole('heading', { name: 'Where do deliveries go?' })).toBeTruthy()
    expect(panelStep('Add your address').getAttribute('aria-current')).toBe('step')
    expect(panelStep('Connect Toast').classList.contains('done')).toBe(true)
    expect(panelStep('Add your restaurant').classList.contains('done')).toBe(true)
  })

  it('goes back a step, where a step already done says so', async () => {
    server({ toast: true })
    renderFlow({ step: 'address' })

    fireEvent.click(await screen.findByRole('button', { name: '‹ Back' }))
    expect(await screen.findByRole('heading', { name: 'Connect Toast' })).toBeTruthy()
    expect(await screen.findByText('Toast is connected.')).toBeTruthy()
  })

  it('opens at the step Home asks for', async () => {
    server()
    renderFlow({ step: 'vendors' })

    expect(await screen.findByRole('heading', { name: 'Add a vendor' })).toBeTruthy()
  })

  it('opened at a later step, says what is still left at the end', async () => {
    server()
    renderFlow({ step: 'vendors' })

    fireEvent.change(await screen.findByLabelText('Vendor name'), { target: { value: 'Costco' } })
    fireEvent.click(screen.getByRole('button', { name: 'Mon' }))
    fireEvent.click(screen.getByRole('button', { name: 'Add vendor' }))

    // Toast and the address were never done, so POWR isn't "ready" yet.
    expect(await screen.findByRole('heading', { name: 'You’re set for now' })).toBeTruthy()
  })

  it('moves focus to each new question and tells screen readers which steps are done', async () => {
    server()
    renderFlow({ step: 'restaurant' })

    expect(await screen.findByText('Your restaurant is added.')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Continue' }))
    const heading = await screen.findByRole('heading', { name: 'Connect Toast' })
    await waitFor(() => expect(document.activeElement).toBe(heading))
    expect(panelStep('Add your restaurant').textContent).toContain('Done: ')
    expect(panelStep('Add your address').textContent).toContain('To do: ')
  })

  it('goes straight to the dashboard when everything is set up', async () => {
    server({ toast: true, address: true, vendors: true })
    renderFlow()

    expect(await screen.findByText('Dashboard')).toBeTruthy()
    expect(finished()).toBe('1')
  })

  it('can be skipped altogether', async () => {
    server()
    renderFlow()

    fireEvent.click(await screen.findByRole('button', { name: 'Skip setup for now' }))
    expect(await screen.findByText('Dashboard')).toBeTruthy()
    expect(finished()).toBe('1')
  })

  it('keeps the owner on the Toast step when Toast refuses the keys', async () => {
    const fetchMock = server()
    fetchMock.mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).endsWith('/api/pos/toast/connection') && init?.method === 'PUT') {
        return Promise.resolve(
          Response.json({ detail: 'Toast did not accept these keys.' }, { status: 400 }),
        )
      }
      if (String(input).endsWith('/api/pos/toast/connection'))
        return Promise.resolve(new Response(null, { status: 404 }))
      return Promise.resolve(Response.json([]))
    })
    renderFlow({ step: 'toast' })

    fireEvent.change(await screen.findByLabelText('Client ID'), { target: { value: 'id' } })
    fireEvent.change(screen.getByLabelText('Client secret'), { target: { value: 'secret' } })
    fireEvent.click(screen.getByRole('button', { name: 'Connect Toast' }))

    await waitFor(() => expect(document.getElementById('setup-toast-error')).not.toBeNull())
    expect(screen.getByRole('heading', { name: 'Connect Toast' })).toBeTruthy()
    expect((screen.getByLabelText('Client secret') as HTMLInputElement).value).toBe('')
  })
})
