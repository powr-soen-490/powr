// Source-File AI Declaration
// AI contribution: 50% or more AI-generated
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { FeatureFlagsProvider } from './providers/FeatureFlagsProvider'

const USER = {
  user_id: '00000000-0000-0000-0000-000000000001',
  restaurant_id: '00000000-0000-0000-0000-000000000002',
  restaurant_name: 'Test Bistro',
  email: 'chef@example.com',
  role: 'owner',
}

function mockMe(response: Response | Error) {
  const fetchMock = vi.fn(() =>
    response instanceof Error ? Promise.reject(response) : Promise.resolve(response),
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

// A fresh response per request, since a response body can only be read once.
function mockSignedIn() {
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL) => Promise.resolve(
    String(input).endsWith('/api/auth/me')
      ? Response.json(USER)
      : new Response(null, { status: 404 }),
  )))
}

function CurrentPath() {
  const { pathname, search } = useLocation()
  return <output data-testid="path">{pathname + search}</output>
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <FeatureFlagsProvider>
        <App />
        <CurrentPath />
      </FeatureFlagsProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('App session restore', () => {
  it('restores the user from the session cookie on a full page load', async () => {
    const fetchMock = mockMe(new Response(JSON.stringify(USER), { status: 200 }))

    renderAt('/login')

    // A restored user is sent away from /login to the dashboard instead of seeing the form.
    expect(await screen.findByRole('navigation')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Log in' })).toBeNull()
    expect(screen.getByTestId('path').textContent).toBe('/app')
    expect(fetchMock).toHaveBeenCalledWith('/api/auth/me', { method: 'GET', credentials: 'include' })
  })

  it('redirects /app to /login when there is no valid session', async () => {
    mockMe(new Response(null, { status: 401 }))

    renderAt('/app')

    expect(await screen.findByRole('button', { name: 'Log in' })).toBeTruthy()
    expect(screen.getByTestId('path').textContent).toBe('/login')
  })

  it('redirects /app to /login when the server cannot be reached', async () => {
    mockMe(new TypeError('Failed to fetch'))

    renderAt('/app')

    expect(await screen.findByRole('button', { name: 'Log in' })).toBeTruthy()
  })

  it('redirects /app/settings/pos to /login when there is no valid session', async () => {
    mockMe(new Response(null, { status: 401 }))

    renderAt('/app/settings/pos')

    expect(await screen.findByRole('button', { name: 'Log in' })).toBeTruthy()
  })
})

describe('Old dashboard links', () => {
  it.each([
    { from: '/', to: '/app' },
    { from: '/settings/pos', to: '/app/settings/pos' },
    { from: '/settings/pos?step=import', to: '/app/settings/pos?step=import' },
  ])('redirects $from to $to', async ({ from, to }) => {
    mockSignedIn()

    renderAt(from)

    await waitFor(() => expect(screen.getByTestId('path').textContent).toBe(to))
  })

  it('sends a signed-out visitor on an old link to /login', async () => {
    mockMe(new Response(null, { status: 401 }))

    renderAt('/')

    expect(await screen.findByRole('button', { name: 'Log in' })).toBeTruthy()
    expect(screen.getByTestId('path').textContent).toBe('/login')
  })

  it('sends unknown paths to the dashboard', async () => {
    mockSignedIn()

    renderAt('/no-such-page')

    await waitFor(() => expect(screen.getByTestId('path').textContent).toBe('/app'))
  })
})
