// Source-File AI Declaration
// AI contribution: 50% or more AI-generated
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import type { AuthUser } from './api/auth'
import { FeatureFlagsProvider } from './providers/FeatureFlagsProvider'

const USER: AuthUser = {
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
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) =>
      Promise.resolve(
        String(input).endsWith('/api/auth/me')
          ? Response.json(USER)
          : new Response(null, { status: 404 }),
      ),
    ),
  )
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
  localStorage.clear()
})

describe('Password recovery', () => {
  const CONFIRMATION = "If an account exists for that email, we'll send you a password reset link."
  const VALID_PASSWORD = 'New!Password123'

  it('opens the request form from login and displays generic confirmation', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ message: CONFIRMATION }), { status: 202 }),
      )
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/login')

    fireEvent.click(await screen.findByRole('link', { name: 'Forgot password?' }))
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'chef@example.com' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send reset link' }))

    expect(await screen.findByText(CONFIRMATION)).toBeTruthy()
    expect(fetchMock).toHaveBeenLastCalledWith(
      '/api/auth/forgot-password',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ email: 'chef@example.com' }),
      }),
    )
  })

  it('validates the new password and returns an already-signed-in user to login', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify(USER), { status: 200 }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/reset-password#token=token-from-email')

    const password = await screen.findByLabelText('New password', { exact: true })
    const confirmation = screen.getByLabelText('Confirm new password')
    const submit = screen.getByRole('button', { name: 'Reset password' })
    fireEvent.change(password, { target: { value: 'weak' } })
    fireEvent.click(submit)
    expect(screen.getByText('Use at least 8 characters.')).toBeTruthy()
    expect(fetchMock).toHaveBeenCalledTimes(1)

    fireEvent.change(password, { target: { value: VALID_PASSWORD } })
    fireEvent.change(confirmation, { target: { value: VALID_PASSWORD } })
    fireEvent.click(submit)
    expect(await screen.findByText('Password updated. Log in with your new password.')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Log in' })).toBeTruthy()
    expect(fetchMock).toHaveBeenLastCalledWith(
      '/api/auth/reset-password',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ token: 'token-from-email', password: VALID_PASSWORD }),
      }),
    )
  })

  it('offers a fresh link when the submitted link has expired', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(new Response(null, { status: 400 }))
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/reset-password#token=expired-token')

    fireEvent.change(await screen.findByLabelText('New password', { exact: true }), {
      target: { value: VALID_PASSWORD },
    })
    fireEvent.change(screen.getByLabelText('Confirm new password'), {
      target: { value: VALID_PASSWORD },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Reset password' }))

    expect(await screen.findByText('This reset link is invalid or has expired.')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Request a new link' }).getAttribute('href')).toBe(
      '/forgot-password',
    )
  })

  it('validates the email locally and lets the user retry a rejected request', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(new Response(null, { status: 422 }))
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ message: CONFIRMATION }), { status: 202 }),
      )
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/forgot-password')

    const email = await screen.findByLabelText('Email')
    const submit = screen.getByRole('button', { name: 'Send reset link' })
    fireEvent.click(submit)
    expect(screen.getByText('Enter your email address.')).toBeTruthy()
    expect(document.activeElement).toBe(email)
    expect(fetchMock).toHaveBeenCalledTimes(1)

    fireEvent.change(email, { target: { value: 'chef@example.com' } })
    fireEvent.click(submit)
    expect(await screen.findByText('Enter a valid email address.')).toBeTruthy()

    fireEvent.change(email, { target: { value: 'cook@example.com' } })
    fireEvent.click(submit)
    expect(await screen.findByText(CONFIRMATION)).toBeTruthy()
    expect(screen.queryByText('Enter a valid email address.')).toBeNull()
  })

  it('offers a fresh link when the reset URL has no token', async () => {
    const fetchMock = mockMe(new Response(null, { status: 401 }))
    renderAt('/reset-password')

    expect(await screen.findByText('This reset link is invalid or has expired.')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Reset password' })).toBeNull()
    fireEvent.click(screen.getByRole('link', { name: 'Request a new link' }))
    expect(await screen.findByRole('button', { name: 'Send reset link' })).toBeTruthy()
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('checks matching passwords and displays the server rate limit message', async () => {
    const detail = 'Too many reset attempts. Please try again later.'
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ detail }), { status: 429 }))
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/reset-password#token=token-from-email')

    const password = await screen.findByLabelText('New password', { exact: true })
    const confirmation = screen.getByLabelText('Confirm new password')
    const submit = screen.getByRole('button', { name: 'Reset password' })
    fireEvent.change(password, { target: { value: VALID_PASSWORD } })
    fireEvent.click(submit)
    expect(screen.getByText('Passwords must match.')).toBeTruthy()
    expect(document.activeElement).toBe(confirmation)
    expect(fetchMock).toHaveBeenCalledTimes(1)

    fireEvent.change(confirmation, { target: { value: VALID_PASSWORD } })
    fireEvent.click(submit)
    expect(await screen.findByText(detail)).toBeTruthy()
    expect(screen.queryByText('Passwords must match.')).toBeNull()
    expect(screen.getByRole('button', { name: 'Reset password' })).toBeTruthy()
  })
})

describe('App session restore', () => {
  it('restores the user from the session cookie on a full page load', async () => {
    const fetchMock = mockMe(new Response(JSON.stringify(USER), { status: 200 }))

    renderAt('/login')

    // A restored user is sent away from /login to the dashboard instead of seeing the form.
    expect(await screen.findByRole('navigation')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Log in' })).toBeNull()
    expect(screen.getByTestId('path').textContent).toBe('/app')
    expect(fetchMock).toHaveBeenCalledWith('/api/auth/me', {
      method: 'GET',
      credentials: 'include',
    })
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

describe('Landing page', () => {
  it('shows the landing page at / to a signed-out visitor', async () => {
    mockMe(new Response(null, { status: 401 }))

    renderAt('/')

    expect(
      await screen.findByRole('heading', {
        level: 1,
        name: 'Stop food waste before it’s ordered.',
      }),
    ).toBeTruthy()
    expect(screen.getByTestId('path').textContent).toBe('/')
  })

  it('shows the landing page while the session check is still running', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => new Promise(() => {})),
    )

    renderAt('/')

    expect(
      await screen.findByRole('heading', {
        level: 1,
        name: 'Stop food waste before it’s ordered.',
      }),
    ).toBeTruthy()
    expect(within(screen.getByRole('banner')).getByRole('link', { name: 'Log in' })).toBeTruthy()
  })

  it('shows the signed-out bar when the session check fails', async () => {
    mockMe(new Error('offline'))

    renderAt('/')

    expect(
      within(await screen.findByRole('banner')).getByRole('link', { name: 'Log in' }),
    ).toBeTruthy()
  })

  it('shows the Profile menu at / to a signed-in visitor', async () => {
    mockSignedIn()

    renderAt('/')

    expect(await screen.findByRole('button', { name: /Profile/ })).toBeTruthy()
    expect(screen.getByTestId('path').textContent).toBe('/')
  })
})

describe('Old dashboard links', () => {
  it.each([
    { from: '/settings/pos', to: '/app/settings/pos' },
    { from: '/settings/pos?step=import', to: '/app/settings/pos?step=import' },
  ])('redirects $from to $to', async ({ from, to }) => {
    mockSignedIn()

    renderAt(from)

    await waitFor(() => expect(screen.getByTestId('path').textContent).toBe(to))
  })

  it('sends a signed-out visitor on an old dashboard link to /login', async () => {
    mockMe(new Response(null, { status: 401 }))

    renderAt('/settings/pos')

    expect(await screen.findByRole('button', { name: 'Log in' })).toBeTruthy()
    expect(screen.getByTestId('path').textContent).toBe('/login')
  })

  it('sends unknown paths to the dashboard', async () => {
    mockSignedIn()

    renderAt('/no-such-page')

    await waitFor(() => expect(screen.getByTestId('path').textContent).toBe('/app'))
  })

  function logIn(user: AuthUser = USER) {
    // The welcome screen only plays when the user hasn't asked for less motion.
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: false,
      media: query,
      addEventListener() {},
      removeEventListener() {},
    }))
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) => {
        if (url === '/api/auth/login')
          return Promise.resolve(new Response(JSON.stringify(user), { status: 200 }))
        if (url === '/api/restaurant') {
          return Promise.resolve(
            Response.json({
              id: USER.restaurant_id,
              name: 'Test Bistro',
              address: null,
              pos_connected: false,
            }),
          )
        }
        return Promise.resolve(new Response(null, { status: 401 }))
      }),
    )
    renderAt('/login')
    return (async () => {
      fireEvent.change(await screen.findByLabelText('Email'), {
        target: { value: 'chef@example.com' },
      })
      fireEvent.change(screen.getByLabelText('Password'), {
        target: { value: 'correct horse battery' },
      })
      fireEvent.click(screen.getByRole('button', { name: 'Log in' }))
    })()
  }

  it('plays the welcome screen after logging in, then shows the dashboard', async () => {
    localStorage.setItem(`powr.setupFinished.${USER.user_id}`, '1')
    await logIn()

    expect(await screen.findByRole('heading', { name: 'Welcome back, Test Bistro' })).toBeTruthy()
    // The dashboard loads behind the welcome screen, which then lifts.
    expect(await screen.findByRole('navigation', {}, { timeout: 4000 })).toBeTruthy()
  })

  it('sends an owner who has not set up POWR to the setup flow after logging in', async () => {
    await logIn()

    expect(
      await screen.findByRole('heading', { name: 'Connect Toast' }, { timeout: 4000 }),
    ).toBeTruthy()
    expect(screen.queryByRole('navigation')).toBeNull()
  })

  it('has a new account add its restaurant first, even after skipping setup before', async () => {
    const newAccount = { ...USER, restaurant_id: null, restaurant_name: null, role: null }
    localStorage.setItem(`powr.setupFinished.${USER.user_id}`, '1')
    await logIn(newAccount)

    expect(
      await screen.findByRole(
        'heading',
        { name: 'What’s your restaurant called?' },
        { timeout: 4000 },
      ),
    ).toBeTruthy()
    expect(screen.queryByRole('navigation')).toBeNull()
  })

  it('sends a session without a restaurant from the dashboard to the setup flow', async () => {
    mockMe(Response.json({ ...USER, restaurant_id: null, restaurant_name: null, role: null }))
    renderAt('/app')

    expect(
      await screen.findByRole('heading', { name: 'What’s your restaurant called?' }),
    ).toBeTruthy()
  })

  it('never sends a kitchen manager to the setup flow', async () => {
    await logIn({ ...USER, role: 'kitchen_manager' })

    expect(await screen.findByRole('navigation', {}, { timeout: 4000 })).toBeTruthy()
    expect(screen.queryByRole('heading', { name: 'Connect Toast' })).toBeNull()
  })
})
