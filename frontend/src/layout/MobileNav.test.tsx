// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter } from 'react-router'
import App from '../App'
import { FeatureFlagsProvider } from '../providers/FeatureFlagsProvider'
import { MobileNav } from './MobileNav'
import { NAV } from './navigation'

const OWNER = {
  user_id: '11111111-1111-1111-1111-111111111111',
  restaurant_id: '22222222-2222-2222-2222-222222222222',
  restaurant_name: 'Mykonos Grill',
  email: 'john@example.com',
  role: 'owner',
}

beforeEach(() => {
  // Every request fails quietly: the Toast status then stays hidden.
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 503 })))
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function tabs() {
  return within(screen.getByRole('navigation', { name: 'Main' }))
}

describe('MobileNav', () => {
  it('shows every page but Settings as a tab, with the current one marked', () => {
    render(<MobileNav page="forecast" items={NAV} onNavigate={() => undefined} user={OWNER} />)

    const names = tabs()
      .getAllByRole('button')
      .map((tab) => tab.textContent)
    expect(names).toEqual(['Home', 'Orders', 'Forecast', 'Menu', 'Vendors', 'Team'])
    expect(tabs().getByRole('button', { name: 'Forecast' }).getAttribute('aria-current')).toBe(
      'page',
    )
    expect(tabs().getByRole('button', { name: 'Home' }).getAttribute('aria-current')).toBeNull()
  })

  it('opens a page from its tab', () => {
    const onNavigate = vi.fn()
    render(<MobileNav page="home" items={NAV} onNavigate={onNavigate} user={OWNER} />)

    fireEvent.click(tabs().getByRole('button', { name: 'Vendors' }))

    expect(onNavigate).toHaveBeenCalledWith('inventory')
  })

  it('opens Settings from the account sheet and closes the sheet', async () => {
    const onNavigate = vi.fn()
    render(<MobileNav page="home" items={NAV} onNavigate={onNavigate} user={OWNER} />)

    fireEvent.click(screen.getByRole('button', { name: 'Account and settings' }))
    const sheet = screen.getByRole('dialog', { name: 'Account and settings' })
    expect(within(sheet).getByText('Mykonos Grill')).toBeTruthy()
    fireEvent.click(within(sheet).getByRole('button', { name: 'Settings' }))

    expect(onNavigate).toHaveBeenCalledWith('settings')
    await waitFor(() =>
      expect(screen.queryByRole('dialog', { name: 'Account and settings' })).toBeNull(),
    )
  })

  it('closes the account sheet with Escape', async () => {
    render(<MobileNav page="home" items={NAV} onNavigate={() => undefined} user={OWNER} />)

    fireEvent.click(screen.getByRole('button', { name: 'Account and settings' }))
    fireEvent.keyDown(document, { key: 'Escape' })

    await waitFor(() =>
      expect(screen.queryByRole('dialog', { name: 'Account and settings' })).toBeNull(),
    )
  })

  it('logs out from the account sheet after asking', async () => {
    const onLoggedOut = vi.fn()
    vi.mocked(fetch).mockResolvedValue(new Response(null, { status: 200 }))
    render(
      <MobileNav
        page="home"
        items={NAV}
        onNavigate={() => undefined}
        user={OWNER}
        onLoggedOut={onLoggedOut}
      />,
    )

    fireEvent.click(screen.getByRole('button', { name: 'Account and settings' }))
    fireEvent.click(
      within(screen.getByRole('dialog', { name: 'Account and settings' })).getByRole('button', {
        name: 'Log out',
      }),
    )
    fireEvent.click(
      within(screen.getByRole('dialog', { name: 'Log out of POWR?' })).getByRole('button', {
        name: 'Log out',
      }),
    )

    await waitFor(() => expect(onLoggedOut).toHaveBeenCalledTimes(1))
  })
})

describe('the phone layout', () => {
  it('replaces the sidebar with the tabs on a narrow screen', async () => {
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: query.includes('max-width'),
      media: query,
      addEventListener() {},
      removeEventListener() {},
    }))
    vi.mocked(fetch).mockImplementation((input) => {
      const url = String(input)
      if (url.endsWith('/api/auth/me')) return Promise.resolve(Response.json(OWNER))
      return Promise.resolve(new Response(null, { status: 503 }))
    })

    render(
      <MemoryRouter initialEntries={['/app']}>
        <FeatureFlagsProvider>
          <App />
        </FeatureFlagsProvider>
      </MemoryRouter>,
    )

    expect(await screen.findByRole('button', { name: 'Account and settings' })).toBeTruthy()
    expect(document.querySelector('.sidebar')).toBeNull()
    expect(document.querySelector('.app-phone')).not.toBeNull()
  })
})
