// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { PosStatus } from './PosStatus'

const CONNECTION = { location_id: 'loc-1', location_name: 'Mykonos Grill' }

function job(overrides: Record<string, unknown>) {
  return {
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
    ...overrides,
  }
}

// Answers the connection and latest-import requests the way the backend would.
function backend(connection: unknown, latest: unknown) {
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input)
      if (url.endsWith('/api/pos/toast/connection')) {
        return Promise.resolve(
          connection === null ? new Response(null, { status: 404 }) : Response.json(connection),
        )
      }
      if (url.endsWith('/api/pos/toast/imports/latest'))
        return Promise.resolve(Response.json(latest))
      return Promise.resolve(new Response(null, { status: 404 }))
    }),
  )
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('PosStatus', () => {
  it('shows when the last import finished', async () => {
    backend(CONNECTION, job({}))
    render(<PosStatus />)

    expect(await screen.findByText('Toast POS connected')).toBeTruthy()
    expect(screen.getByText('Synced 2 h ago')).toBeTruthy()
  })

  it('shows an import in progress', async () => {
    backend(CONNECTION, job({ status: 'running', percent: 40, finished_at: null }))
    render(<PosStatus />)

    expect(await screen.findByText('Importing sales… 40%')).toBeTruthy()
  })

  it('warns when the last import failed', async () => {
    backend(CONNECTION, job({ status: 'failed', error: 'Toast is down', finished_at: null }))
    render(<PosStatus />)

    expect(await screen.findByText('Last import failed')).toBeTruthy()
  })

  it('says when nothing was imported yet', async () => {
    backend(CONNECTION, null)
    render(<PosStatus />)

    expect(await screen.findByText('No sales imported yet')).toBeTruthy()
  })

  it('links to the Toast page when Toast is not connected', async () => {
    backend(null, null)
    render(<PosStatus />)

    expect(await screen.findByText('Toast POS not connected')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Connect Toast' }).getAttribute('href')).toBe(
      '/app/settings/pos',
    )
  })

  it('updates without a page refresh when the import finishes', async () => {
    backend(CONNECTION, job({ status: 'running', percent: 40, finished_at: null }))
    render(<PosStatus />)
    expect(await screen.findByText('Importing sales… 40%')).toBeTruthy()

    backend(CONNECTION, job({ finished_at: new Date().toISOString() }))
    fireEvent.focus(window)

    expect(await screen.findByText('Synced just now')).toBeTruthy()
  })

  it('shows nothing when the user may not read the POS settings', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 403 })))
    render(<PosStatus />)

    await Promise.resolve()
    expect(screen.queryByRole('status')).toBeNull()
  })
})
