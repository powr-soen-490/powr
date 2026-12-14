// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AccessRequests } from './AccessRequests'

function accessRequest(
  status: 'pending' | 'approved' | 'declined' = 'pending',
  role: 'owner' | 'kitchen_manager' = 'kitchen_manager',
) {
  return {
    id: 'request-1',
    role,
    email: role === 'owner' ? 'owner@example.com' : 'manager@example.com',
    status,
    restaurant_id: role === 'owner' ? null : 'restaurant-1',
    restaurant_name: role === 'owner' ? null : 'Mykonos Grill',
    requested_by_email: 'team@powr.example.com',
    decided_by_email: status === 'pending' ? null : 'team@powr.example.com',
    decided_at: status === 'pending' ? null : '2026-12-10T12:00:00Z',
    created_at: '2026-12-10T11:00:00Z',
    invite_expires_at: status === 'approved' ? '2026-12-17T12:00:00Z' : null,
    invite_accepted_at: null,
  }
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('Access requests page', () => {
  it('lists requests and sends an owner invitation by email', async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).endsWith('/api/admin/onboarding-progress')) {
        return Promise.resolve(Response.json([]))
      }
      if (String(input).endsWith('/api/admin/access-requests') && init?.method === 'GET') {
        return Promise.resolve(Response.json([accessRequest()]))
      }
      if (String(input).endsWith('/api/admin/access-requests/owner-invites')) {
        return Promise.resolve(
          Response.json(
            {
              request: accessRequest('approved', 'owner'),
              email_sent: true,
            },
            { status: 201 },
          ),
        )
      }
      return Promise.resolve(new Response(null, { status: 404 }))
    })
    vi.stubGlobal('fetch', fetchMock)
    render(<AccessRequests />)

    expect(await screen.findByText('manager@example.com')).toBeTruthy()
    fireEvent.change(screen.getByLabelText('Email address'), {
      target: { value: 'owner@example.com' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Invite owner' }))

    expect((await screen.findByRole('status')).textContent).toContain(
      'Owner invitation sent to owner@example.com.',
    )
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/admin/access-requests/owner-invites'),
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ email: 'owner@example.com' }),
      }),
    )
  })

  it('approves a pending request and reports when its email could not be sent', async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      if (String(input).endsWith('/api/admin/onboarding-progress')) {
        return Promise.resolve(Response.json([]))
      }
      if (String(input).endsWith('/api/admin/access-requests')) {
        return Promise.resolve(Response.json([accessRequest()]))
      }
      if (String(input).endsWith('/request-1/approve')) {
        return Promise.resolve(
          Response.json({
            request: accessRequest('approved'),
            email_sent: false,
          }),
        )
      }
      return Promise.resolve(new Response(null, { status: 404 }))
    })
    vi.stubGlobal('fetch', fetchMock)
    render(<AccessRequests />)

    fireEvent.click(await screen.findByRole('button', { name: 'Approve' }))

    expect((await screen.findByRole('alert')).textContent).toContain(
      'Approved manager@example.com, but the invitation email could not be sent.',
    )
    expect(await screen.findByRole('button', { name: 'Resend invite' })).toBeTruthy()
  })

  it('resends an invitation link for an approved request', async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      if (String(input).endsWith('/api/admin/onboarding-progress')) {
        return Promise.resolve(Response.json([]))
      }
      if (String(input).endsWith('/api/admin/access-requests')) {
        return Promise.resolve(Response.json([accessRequest('approved')]))
      }
      if (String(input).endsWith('/request-1/resend')) {
        return Promise.resolve(
          Response.json({
            request: accessRequest('approved'),
            email_sent: true,
          }),
        )
      }
      return Promise.resolve(new Response(null, { status: 404 }))
    })
    vi.stubGlobal('fetch', fetchMock)
    render(<AccessRequests />)

    fireEvent.click(await screen.findByRole('button', { name: 'Resend invite' }))

    await waitFor(() => {
      expect(screen.getByRole('status').textContent).toContain(
        'A new invitation link was sent to manager@example.com.',
      )
    })
  })

  it('declines a pending request', async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      if (String(input).endsWith('/api/admin/onboarding-progress')) {
        return Promise.resolve(Response.json([]))
      }
      if (String(input).endsWith('/api/admin/access-requests')) {
        return Promise.resolve(Response.json([accessRequest()]))
      }
      if (String(input).endsWith('/request-1/decline')) {
        return Promise.resolve(
          Response.json({
            request: accessRequest('declined'),
            email_sent: true,
          }),
        )
      }
      return Promise.resolve(new Response(null, { status: 404 }))
    })
    vi.stubGlobal('fetch', fetchMock)
    render(<AccessRequests />)

    fireEvent.click(await screen.findByRole('button', { name: 'Decline' }))

    expect(await screen.findByText('Declined')).toBeTruthy()
    expect(await screen.findByRole('status')).toBeTruthy()
  })

  it('shows what a landing-page owner sent and lets the team approve a waitlisted request', async () => {
    const waitlisted = {
      ...accessRequest('pending', 'owner'),
      status: 'waitlist',
      restaurant_name: 'Athens Taverna',
      requester_name: 'Elena Kostas',
      city: 'Laval',
      pos: 'other',
      website: 'athens.example.com',
      note: 'We use Square today.',
      requested_by_email: null,
    }
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      if (String(input).endsWith('/api/admin/onboarding-progress')) {
        return Promise.resolve(Response.json([]))
      }
      if (String(input).endsWith('/api/admin/access-requests')) {
        return Promise.resolve(Response.json([waitlisted]))
      }
      if (String(input).endsWith('/request-1/approve')) {
        return Promise.resolve(
          Response.json({ request: { ...waitlisted, status: 'approved' }, email_sent: true }),
        )
      }
      return Promise.resolve(new Response(null, { status: 404 }))
    })
    vi.stubGlobal('fetch', fetchMock)
    render(<AccessRequests />)

    expect(await screen.findByText('Elena Kostas')).toBeTruthy()
    for (const text of ['Athens Taverna', 'Laval', 'Other', 'athens.example.com']) {
      expect(screen.getByText(text)).toBeTruthy()
    }
    expect(screen.getByText('We use Square today.')).toBeTruthy()
    expect(screen.getByText('Self-request')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Decline' })).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Approve' }))

    expect((await screen.findByRole('status')).textContent).toContain(
      'Approved owner@example.com; the invitation email was sent.',
    )
  })

  it('shows the current onboarding step and its tracked duration', async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      if (String(input).endsWith('/api/admin/access-requests')) {
        return Promise.resolve(Response.json([]))
      }
      if (String(input).endsWith('/api/admin/onboarding-progress')) {
        return Promise.resolve(
          Response.json([
            {
              restaurant_id: 'restaurant-1',
              restaurant_name: 'Mykonos Grill',
              created_at: '2026-12-01T10:00:00Z',
              current_step: 'address',
              step_started_at: new Date(Date.now() - 3 * 60 * 60 * 1000).toISOString(),
              duration_is_estimated: false,
            },
          ]),
        )
      }
      return Promise.resolve(new Response(null, { status: 404 }))
    })
    vi.stubGlobal('fetch', fetchMock)
    render(<AccessRequests />)

    expect(await screen.findByText('Add delivery address')).toBeTruthy()
    expect(await screen.findByText(/2h 59m|3h 0m/)).toBeTruthy()
  })

  it('explains that existing restaurants have a tracking baseline, not a historical duration', async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      if (String(input).endsWith('/api/admin/access-requests')) {
        return Promise.resolve(Response.json([]))
      }
      if (String(input).endsWith('/api/admin/onboarding-progress')) {
        return Promise.resolve(
          Response.json([
            {
              restaurant_id: 'restaurant-1',
              restaurant_name: 'Mykonos Grill',
              created_at: '2026-12-01T10:00:00Z',
              current_step: 'toast',
              step_started_at: '2026-12-11T12:00:00Z',
              duration_is_estimated: true,
            },
          ]),
        )
      }
      return Promise.resolve(new Response(null, { status: 404 }))
    })
    vi.stubGlobal('fetch', fetchMock)
    render(<AccessRequests />)

    expect(await screen.findByText(/Exact time at this step wasn’t tracked/)).toBeTruthy()
  })
})
