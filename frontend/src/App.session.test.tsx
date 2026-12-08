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
  localStorage.clear()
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

  function logIn(user: typeof USER = USER) {
    // The welcome screen only plays when the user hasn't asked for less motion.
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: false, media: query, addEventListener() {}, removeEventListener() {} }))
    vi.stubGlobal('fetch', vi.fn((url: string) =>
      Promise.resolve(url === '/api/auth/login'
        ? new Response(JSON.stringify(user), { status: 200 })
        : new Response(null, { status: 401 })),
    ))
    renderAt('/login')
    return (async () => {
      fireEvent.change(await screen.findByLabelText('Email'), { target: { value: 'chef@example.com' } })
      fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'correct horse battery' } })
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

    expect(await screen.findByRole('heading', { name: 'What should we call you?' }, { timeout: 4000 })).toBeTruthy()
    expect(screen.queryByRole('navigation')).toBeNull()
  })

  it('never sends a kitchen manager to the setup flow', async () => {
    await logIn({ ...USER, role: 'kitchen_manager' })

    expect(await screen.findByRole('navigation', {}, { timeout: 4000 })).toBeTruthy()
    expect(screen.queryByRole('heading', { name: 'What should we call you?' })).toBeNull()
  })
})
