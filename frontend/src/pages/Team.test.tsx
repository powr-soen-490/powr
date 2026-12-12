// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Team } from './Team'

const OWNER = {
  user_id: 'owner-1',
  restaurant_id: 'restaurant-1',
  restaurant_name: 'Mykonos Grill',
  email: 'owner@example.com',
  role: 'owner' as const,
}

function request(status: 'pending' | 'approved' = 'pending') {
  return {
    id: 'request-1',
    role: 'kitchen_manager' as const,
    email: 'manager@example.com',
    status,
    restaurant_id: 'restaurant-1',
    restaurant_name: 'Mykonos Grill',
    requested_by_email: 'owner@example.com',
    decided_by_email: status === 'approved' ? 'team@powr.example.com' : null,
    decided_at: status === 'approved' ? '2026-12-10T12:00:00Z' : null,
    created_at: '2026-12-10T11:00:00Z',
    invite_expires_at: null,
    invite_accepted_at: null,
  }
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('Team page', () => {
  it('creates a pending request and shows that it is waiting for powr approval', async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).endsWith('/api/invites/requests')) {
        return Promise.resolve(Response.json([]))
      }
      if (String(input).endsWith('/api/invites') && init?.method === 'POST') {
        return Promise.resolve(Response.json(request(), { status: 201 }))
      }
      return Promise.resolve(new Response(null, { status: 404 }))
    })
    vi.stubGlobal('fetch', fetchMock)
    render(<Team user={OWNER} />)

    fireEvent.change(await screen.findByLabelText('Email address'), {
      target: { value: 'manager@example.com' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Request invite' }))

    expect((await screen.findByRole('status')).textContent).toMatch(/request sent/i)
    expect(await screen.findByText('Waiting for powr approval')).toBeTruthy()
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/invites'),
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ email: 'manager@example.com' }),
      }),
    )
  })

  it('refreshes the request status after the powr team decides', async () => {
    let status: 'pending' | 'approved' = 'pending'
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      if (String(input).endsWith('/api/invites/requests')) {
        return Promise.resolve(Response.json([request(status)]))
      }
      return Promise.resolve(new Response(null, { status: 404 }))
    })
    vi.stubGlobal('fetch', fetchMock)
    render(<Team user={OWNER} />)

    expect(await screen.findByText('Waiting for powr approval')).toBeTruthy()
    status = 'approved'
    fireEvent.click(screen.getByRole('button', { name: 'Refresh status' }))

    await waitFor(() => {
      expect(screen.getByText('Approved · invite email sent')).toBeTruthy()
    })
  })
})
