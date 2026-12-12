// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Settings } from './Settings'

const OWNER = {
  user_id: 'user-1',
  restaurant_id: 'restaurant-1',
  restaurant_name: 'Mykonos Grill',
  email: 'john@example.com',
  role: 'owner',
}

const DONE = {
  id: 'job-1',
  status: 'done',
  start_date: '2026-11-09',
  end_date: '2026-11-15',
  last_completed_date: '2026-11-15',
  days_completed: 7,
  total_days: 7,
  percent: 100,
  orders_imported: 120,
  items_imported: 300,
  error: null,
  created_at: '2026-11-30T10:00:00Z',
  finished_at: new Date(Date.now() - 2 * 3_600_000).toISOString(),
}

function backend(connected: boolean) {
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input)
      if (url.endsWith('/api/pos/toast/connection')) {
        return Promise.resolve(
          connected
            ? Response.json({ location_id: 'loc-1', location_name: 'Mykonos Grill - Boca' })
            : new Response(null, { status: 404 }),
        )
      }
      if (url.endsWith('/api/pos/toast/imports/latest')) return Promise.resolve(Response.json(DONE))
      return Promise.resolve(new Response(null, { status: 404 }))
    }),
  )
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('Settings page', () => {
  it('shows the Toast connection and opens the sales import', async () => {
    backend(true)
    render(<Settings user={OWNER} />)

    const toast = await screen.findByRole('region', { name: 'Toast POS' })
    expect(within(toast).getByText('Connected')).toBeTruthy()
    expect(
      within(toast).getByText('Linked to “Mykonos Grill - Boca” · synced 2 h ago'),
    ).toBeTruthy()
    expect(
      within(toast).getByRole('link', { name: 'Manage connection' }).getAttribute('href'),
    ).toBe('/app/settings/pos')

    fireEvent.click(within(toast).getByRole('button', { name: 'Import sales' }))
    expect(await screen.findByRole('heading', { name: /Import sales history/i })).toBeTruthy()
  })

  it('offers to connect Toast when it is not connected', async () => {
    backend(false)
    render(<Settings user={OWNER} />)

    const toast = await screen.findByRole('region', { name: 'Toast POS' })
    expect(within(toast).getByText('Not connected')).toBeTruthy()
    expect(within(toast).getByRole('link', { name: 'Connect Toast' })).toBeTruthy()
  })

  it('shows the restaurant and the signed-in account', () => {
    backend(true)
    render(<Settings user={OWNER} />)

    const account = screen.getByRole('region', { name: 'Restaurant & account' })
    expect(within(account).getByText('Mykonos Grill')).toBeTruthy()
    expect(within(account).getByText('john@example.com')).toBeTruthy()
    expect(within(account).getByText('Owner')).toBeTruthy()
  })

  it('shows the account of a user who has no restaurant yet, without a role or photo', () => {
    backend(false)
    render(
      <Settings
        user={{ user_id: 'user-2', restaurant_id: null, email: 'new@example.com', role: null }}
      />,
    )
    const account = screen.getByRole('region', { name: 'Restaurant & account' })

    expect(within(account).getByText('new@example.com')).toBeTruthy()
    expect(within(account).queryByText('Owner')).toBeNull()
    expect(within(account).queryByText('Kitchen manager')).toBeNull()
    fireEvent.click(within(account).getByRole('button', { name: 'Edit' }))
    expect(within(account).queryByText(/restaurant photo/i)).toBeNull()
  })

  it('shows the delivery address only when there is a current restaurant', () => {
    backend(true)
    const { unmount } = render(<Settings user={OWNER} />)
    expect(screen.getByRole('region', { name: 'Delivery address' })).toBeTruthy()
    unmount()

    render(
      <Settings
        user={{ user_id: 'user-2', restaurant_id: null, email: 'new@example.com', role: null }}
      />,
    )
    expect(screen.queryByRole('region', { name: 'Delivery address' })).toBeNull()
  })

  it('switches units and theme', () => {
    backend(true)
    render(<Settings user={OWNER} />)
    const us = screen.getByRole('button', { name: 'US (lb)' })
    const dark = screen.getByRole('button', { name: 'Dark' })

    fireEvent.click(us)
    fireEvent.click(dark)

    expect(us.getAttribute('aria-pressed')).toBe('true')
    expect(screen.getByRole('button', { name: 'Metric (kg)' }).getAttribute('aria-pressed')).toBe(
      'false',
    )
    expect(dark.getAttribute('aria-pressed')).toBe('true')
    expect(localStorage.getItem('powr.theme')).toBe('dark')
    localStorage.clear()
  })

  it('removes the restaurant photo only when the edit is saved', () => {
    backend(true)
    localStorage.setItem('powr.picture.restaurant.restaurant-1', 'data:image/jpeg;base64,AAAA')
    render(<Settings user={OWNER} />)
    const account = screen.getByRole('region', { name: 'Restaurant & account' })

    fireEvent.click(within(account).getByRole('button', { name: 'Edit' }))
    fireEvent.click(within(account).getByRole('button', { name: 'Remove photo' }))
    expect(localStorage.getItem('powr.picture.restaurant.restaurant-1')).not.toBeNull()
    fireEvent.click(within(account).getByRole('button', { name: 'Save' }))

    expect(localStorage.getItem('powr.picture.restaurant.restaurant-1')).toBeNull()
    expect(within(account).getByText('MG')).toBeTruthy()
    localStorage.clear()
  })

  it('has no notification settings yet', () => {
    backend(true)
    render(<Settings user={OWNER} />)

    expect(screen.queryByText(/notifications|running low/i)).toBeNull()
  })

  it('edits the first name Home greets you with', () => {
    backend(true)
    render(<Settings user={OWNER} />)
    const account = screen.getByRole('region', { name: 'Restaurant & account' })
    expect(within(account).queryByRole('textbox', { name: 'Name' })).toBeNull()
    expect(within(account).getByText('Not added')).toBeTruthy()

    fireEvent.click(within(account).getByRole('button', { name: 'Edit' }))
    fireEvent.change(within(account).getByRole('textbox', { name: 'Name' }), {
      target: { value: 'Nobody' },
    })
    fireEvent.click(within(account).getByRole('button', { name: 'Cancel' }))
    expect(localStorage.getItem('powr.firstName.user-1')).toBeNull()

    fireEvent.click(within(account).getByRole('button', { name: 'Edit' }))
    fireEvent.change(within(account).getByRole('textbox', { name: 'Name' }), {
      target: { value: ' Marco ' },
    })
    fireEvent.click(within(account).getByRole('button', { name: 'Save' }))

    expect(localStorage.getItem('powr.firstName.user-1')).toBe('Marco')
    expect(within(account).getByText('Marco')).toBeTruthy()
    localStorage.clear()
  })

  it('shows the first name from sign-up when none was edited', () => {
    backend(true)
    render(<Settings user={{ ...OWNER, first_name: 'John' }} />)
    const account = screen.getByRole('region', { name: 'Restaurant & account' })

    expect(within(account).getByText('John')).toBeTruthy()
    expect(within(account).queryByText('Not added')).toBeNull()
  })
})
