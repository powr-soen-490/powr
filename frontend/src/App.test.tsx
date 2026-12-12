// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter } from 'react-router'
import App from './App'
import { PAGE_FLAG_NAMES, SALES_IMPORT_LINK, type PageFlag } from './layout/navigation'

const flagHooks = vi.hoisted(() => ({
  useFlags: vi.fn(),
  useFlagsmithLoading: vi.fn(),
}))

vi.mock('@flagsmith/flagsmith/react', () => flagHooks)

function makeFlags(enabled: PageFlag[] = []) {
  return Object.fromEntries(
    PAGE_FLAG_NAMES.map((name) => [name, { enabled: enabled.includes(name), value: null }]),
  )
}

const SIGNED_IN_OWNER = {
  user_id: 'user-1',
  restaurant_id: 'restaurant-1',
  restaurant_name: 'Mykonos Grill',
  email: 'john@example.com',
  role: 'owner',
}

// The session check answers with a signed-in owner; every other request is refused, so the
// pages show their own empty or error states.
function fakeBackend(input: RequestInfo | URL): Promise<Response> {
  if (String(input).endsWith('/api/auth/me')) {
    return Promise.resolve(Response.json(SIGNED_IN_OWNER))
  }
  return Promise.resolve(new Response(null, { status: 401 }))
}

// state is what a link sent along, e.g. SALES_IMPORT_LINK from the Toast connection page.
function renderDashboard(state?: unknown, pathname = '/app') {
  return render(
    <MemoryRouter initialEntries={[{ pathname, state }]}>
      <App />
    </MemoryRouter>,
  )
}

describe('feature-flagged dashboard', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn(fakeBackend))
    flagHooks.useFlags.mockReturnValue(makeFlags(PAGE_FLAG_NAMES))
    flagHooks.useFlagsmithLoading.mockReturnValue({ isLoading: false, error: null })
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
    vi.clearAllMocks()
  })

  it('shows a loading state while Flagsmith loads', async () => {
    flagHooks.useFlagsmithLoading.mockReturnValue({ isLoading: true, error: null })

    renderDashboard()

    // The session check shows its own loader first; then the dashboard's.
    expect(await screen.findByText('Getting your dashboard ready…')).toBeTruthy()
    expect(screen.queryByRole('navigation', { name: 'Main' })).toBeNull()
  })

  it('shows only enabled pages and selects an enabled page when Home is disabled', async () => {
    flagHooks.useFlags.mockReturnValue(makeFlags(['page_forecast']))

    renderDashboard()

    expect(screen.queryByRole('button', { name: 'Home' })).toBeNull()
    expect(
      (await screen.findByRole('button', { name: 'Forecast' })).getAttribute('aria-current'),
    ).toBe('page')
    expect(screen.getByRole('heading', { name: 'Forecast' })).not.toBeNull()
  })

  it('shows the empty state when all pages are disabled', async () => {
    flagHooks.useFlags.mockReturnValue(makeFlags())

    renderDashboard()

    expect(await screen.findByText('No pages are enabled for this environment.')).toBeTruthy()
    expect(screen.getByRole('navigation', { name: 'Main' })).not.toBeNull()
    expect(screen.queryByRole('button', { name: 'Home' })).toBeNull()
  })

  it('reports refresh errors while keeping disabled pages hidden', async () => {
    flagHooks.useFlags.mockReturnValue(makeFlags(['page_home']))
    flagHooks.useFlagsmithLoading.mockReturnValue({
      isLoading: false,
      error: new Error('offline'),
    })

    renderDashboard()

    expect((await screen.findByRole('alert')).textContent).toContain(
      'Feature flags could not be refreshed. Disabled pages remain hidden.',
    )
    expect(screen.queryByRole('button', { name: 'Home' })).not.toBeNull()
    expect(screen.queryByRole('button', { name: 'Forecast' })).toBeNull()
  })

  it('navigates to another enabled page', async () => {
    renderDashboard()

    fireEvent.click(await screen.findByRole('button', { name: 'Forecast' }))

    expect(screen.getByRole('heading', { name: 'Forecast' })).not.toBeNull()
    expect(screen.getByRole('button', { name: 'Forecast' }).getAttribute('aria-current')).toBe(
      'page',
    )
  })

  it('opens the Team page for an owner', async () => {
    renderDashboard()

    expect(screen.queryByRole('button', { name: 'Access requests' })).toBeNull()
    fireEvent.click(await screen.findByRole('button', { name: 'Team' }))

    expect(await screen.findByRole('heading', { name: 'Team' })).not.toBeNull()
  })

  it('lets a platform admin without a restaurant open the Access requests page', async () => {
    flagHooks.useFlags.mockReturnValue(makeFlags())
    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) => {
        if (String(input).endsWith('/api/auth/me')) {
          return Promise.resolve(
            Response.json({
              user_id: 'admin-1',
              restaurant_id: null,
              email: 'team@powr.example.com',
              role: null,
              is_platform_admin: true,
            }),
          )
        }
        if (String(input).endsWith('/api/admin/access-requests')) {
          return Promise.resolve(Response.json([]))
        }
        return Promise.resolve(new Response(null, { status: 401 }))
      }),
    )

    renderDashboard()

    expect(await screen.findByRole('heading', { name: 'Access requests' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Access requests' })).toBeTruthy()
    expect(screen.queryByRole('heading', { name: 'Set up your restaurant' })).toBeNull()
  })

  it('opens Import sales history when a link asks for it, then Settings as usual', async () => {
    renderDashboard(SALES_IMPORT_LINK)

    expect(await screen.findByRole('heading', { name: 'Import sales history' })).not.toBeNull()
    expect(screen.getByRole('button', { name: 'Settings' }).getAttribute('aria-current')).toBe(
      'page',
    )

    fireEvent.click(screen.getByRole('button', { name: 'Home' }))
    fireEvent.click(screen.getByRole('button', { name: 'Settings' }))

    expect(screen.getByRole('heading', { name: 'Settings' })).not.toBeNull()
    expect(screen.queryByRole('heading', { name: 'Import sales history' })).toBeNull()
  })

  it('keeps the page an old link to / asked for after redirecting to /app', async () => {
    renderDashboard(SALES_IMPORT_LINK, '/')

    expect(await screen.findByRole('heading', { name: 'Import sales history' })).not.toBeNull()
  })

  it('opens Home when a link asks for a page it does not know', async () => {
    renderDashboard({ page: 'admin', settingsView: 'pos' })

    expect((await screen.findByRole('button', { name: 'Home' })).getAttribute('aria-current')).toBe(
      'page',
    )
  })
})
