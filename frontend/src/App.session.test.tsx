// Source-File AI Declaration
// AI contribution: 50% or more AI-generated
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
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

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <FeatureFlagsProvider>
        <App />
      </FeatureFlagsProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('Password recovery', () => {
  const CONFIRMATION = "If an account exists for that email, we'll send you a password reset link."
  const VALID_PASSWORD = 'New!Password123'

  it('opens the request form from login and displays generic confirmation', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ message: CONFIRMATION }), { status: 202 }))
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/login')

    fireEvent.click(await screen.findByRole('link', { name: 'Forgot password?' }))
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'chef@example.com' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send reset link' }))

    expect(await screen.findByText(CONFIRMATION)).toBeTruthy()
    expect(fetchMock).toHaveBeenLastCalledWith('/api/auth/forgot-password', expect.objectContaining({
      method: 'POST', body: JSON.stringify({ email: 'chef@example.com' }),
    }))
  })

  it('validates the new password and returns an already-signed-in user to login', async () => {
    const fetchMock = vi.fn()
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
    expect(fetchMock).toHaveBeenLastCalledWith('/api/auth/reset-password', expect.objectContaining({
      method: 'POST', body: JSON.stringify({ token: 'token-from-email', password: VALID_PASSWORD }),
    }))
  })

  it('offers a fresh link when the submitted link has expired', async () => {
    const fetchMock = vi.fn()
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
    expect(screen.getByRole('link', { name: 'Request a new link' }).getAttribute('href')).toBe('/forgot-password')
  })
})

describe('App session restore', () => {
  it('restores the user from the session cookie on a full page load', async () => {
    const fetchMock = mockMe(new Response(JSON.stringify(USER), { status: 200 }))

    renderAt('/login')

    // A restored user is sent away from /login instead of seeing the form.
    expect(await screen.findByRole('navigation')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Log in' })).toBeNull()
    expect(fetchMock).toHaveBeenCalledWith('/api/auth/me', { method: 'GET', credentials: 'include' })
  })

  it('redirects to /login when there is no valid session', async () => {
    mockMe(new Response(null, { status: 401 }))

    renderAt('/')

    expect(await screen.findByRole('button', { name: 'Log in' })).toBeTruthy()
  })

  it('redirects to /login when the server cannot be reached', async () => {
    mockMe(new TypeError('Failed to fetch'))

    renderAt('/')

    expect(await screen.findByRole('button', { name: 'Log in' })).toBeTruthy()
  })
})
