// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SyncPill } from './SyncPill'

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
            ? Response.json({ location_id: 'loc-1', location_name: 'Mykonos Grill' })
            : new Response(null, { status: 404 }),
        )
      }
      return Promise.resolve(Response.json(DONE))
    }),
  )
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('SyncPill', () => {
  it('shows when Toast last synced and opens the import on Sync now', async () => {
    backend(true)
    const onSync = vi.fn()
    render(<SyncPill onSync={onSync} />)

    expect(await screen.findByText('Toast POS · synced 2 h ago')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Sync now' }))
    expect(onSync).toHaveBeenCalledTimes(1)
  })

  it('has no Sync now button when the import page is off', async () => {
    backend(true)
    render(<SyncPill />)

    expect(await screen.findByText('Toast POS · synced 2 h ago')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Sync now' })).toBeNull()
  })

  it('links to the Toast page when Toast is not connected', async () => {
    backend(false)
    render(<SyncPill />)

    expect(await screen.findByText('Toast POS · not connected')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Connect' }).getAttribute('href')).toBe(
      '/app/settings/pos',
    )
  })
})
