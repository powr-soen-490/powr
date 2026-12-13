// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import i18n from '../../lib/i18n'
import { trackEvent } from '../../lib/usage'
import type { AuthUser } from '../../api/auth'
import { LandingPage } from './LandingPage'

vi.mock('../../lib/usage', () => ({ trackEvent: vi.fn() }))

const USER: AuthUser = {
  user_id: '00000000-0000-0000-0000-000000000001',
  restaurant_id: '00000000-0000-0000-0000-000000000002',
  restaurant_name: 'Test Bistro',
  email: 'chef@example.com',
  role: 'owner',
}

function renderLanding(user: AuthUser | null = null, onLoggedOut = vi.fn()) {
  return render(
    <MemoryRouter>
      <LandingPage user={user} onLoggedOut={onLoggedOut} />
    </MemoryRouter>,
  )
}

function topBar() {
  return within(screen.getByRole('banner'))
}

afterEach(async () => {
  cleanup()
  vi.clearAllMocks()
  await i18n.changeLanguage('en')
  localStorage.clear()
})

describe('Landing page top bar', () => {
  it('shows Log in and Request access to a signed-out visitor', () => {
    renderLanding()

    expect(topBar().getByRole('link', { name: 'Log in' }).getAttribute('href')).toBe('/login')
    expect(topBar().getByRole('link', { name: 'Request access' }).getAttribute('href')).toBe(
      '#request',
    )
    const nav = within(screen.getByRole('navigation', { name: 'Main' }))
    expect(nav.getByRole('link', { name: 'Features' }).getAttribute('href')).toBe('#features')
    expect(nav.getByRole('link', { name: 'About' }).getAttribute('href')).toBe('#about')
    expect(topBar().queryByRole('button', { name: /Profile/ })).toBeNull()
  })

  it('shows a Profile menu with Dashboard and Log out to a signed-in visitor', () => {
    renderLanding(USER)

    expect(topBar().queryByRole('link', { name: 'Log in' })).toBeNull()
    // An account already has access, so the bar does not offer to request it.
    expect(topBar().queryByRole('link', { name: 'Request access' })).toBeNull()
    fireEvent.click(topBar().getByRole('button', { name: /Profile/ }))

    expect(screen.getByRole('menuitem', { name: 'Dashboard' }).getAttribute('href')).toBe('/app')
    fireEvent.click(screen.getByRole('menuitem', { name: 'Log out' }))
    expect(screen.getByRole('heading', { name: 'Log out of POWR?' })).toBeTruthy()
  })

  it('sends a signed-in visitor from the hero to the dashboard', () => {
    renderLanding(USER)

    const hero = within(document.getElementById('top') as HTMLElement)
    expect(hero.getByRole('link', { name: 'Go to dashboard' }).getAttribute('href')).toBe('/app')
    expect(hero.queryByRole('link', { name: 'Request access' })).toBeNull()
  })

  it('says which account is signed in at the top of the profile menu', async () => {
    renderLanding(USER)
    fireEvent.click(topBar().getByRole('button', { name: /Profile/ }))

    const menu = within(screen.getByRole('menu'))
    expect(menu.getByText('Account')).toBeTruthy()
    expect(menu.getByText('chef@example.com')).toBeTruthy()

    await act(() => i18n.changeLanguage('fr'))

    expect(within(screen.getByRole('menu')).getByText('Compte')).toBeTruthy()
  })

  it('closes the profile menu on Escape', () => {
    renderLanding(USER)
    const profile = topBar().getByRole('button', { name: /Profile/ })
    fireEvent.click(profile)

    fireEvent.keyDown(screen.getByRole('menu'), { key: 'Escape' })

    expect(screen.queryByRole('menu')).toBeNull()
    expect(document.activeElement).toBe(profile)
  })

  it('switches the page to French and remembers it', () => {
    renderLanding()
    const french = topBar().getByRole('button', { name: 'FR' })
    expect(french.getAttribute('aria-pressed')).toBe('false')

    fireEvent.click(french)

    expect(topBar().getByRole('button', { name: 'FR' }).getAttribute('aria-pressed')).toBe('true')
    expect(topBar().getByRole('link', { name: 'Se connecter' })).toBeTruthy()
    expect(localStorage.getItem('powr.language')).toBe('fr')
  })

  it('keeps the recipe drawing in English, like the screenshots, when the page is in French', () => {
    renderLanding()

    fireEvent.click(topBar().getByRole('button', { name: 'FR' }))

    expect(screen.getByRole('heading', { level: 3, name: 'Éditeur de recettes' })).toBeTruthy()
    expect(screen.getByText('Chicken souvlaki plate')).toBeTruthy()
  })

  it('counts one page visit', () => {
    renderLanding()

    expect(trackEvent).toHaveBeenCalledExactlyOnceWith('landing_page_view')
  })

  it('sets the page language only while the landing page is shown', () => {
    const { unmount } = renderLanding()
    fireEvent.click(topBar().getByRole('button', { name: 'FR' }))
    expect(document.documentElement.lang).toBe('fr')

    unmount()

    expect(document.documentElement.lang).toBe('en')
  })

  it('moves the language highlight to the chosen language', () => {
    renderLanding()
    const english = topBar().getByRole('button', { name: 'EN' })
    expect(english.querySelector('.landing-lang-pill')).not.toBeNull()

    fireEvent.click(topBar().getByRole('button', { name: 'FR' }))

    expect(
      topBar().getByRole('button', { name: 'EN' }).querySelector('.landing-lang-pill'),
    ).toBeNull()
    expect(
      topBar().getByRole('button', { name: 'FR' }).querySelector('.landing-lang-pill'),
    ).not.toBeNull()
  })

  it('keeps both translations of the bar labels so its width does not change with the language', () => {
    renderLanding()
    const login = topBar().getByRole('link', { name: 'Log in' })

    expect(login.textContent).toContain('Se connecter')
    fireEvent.click(topBar().getByRole('button', { name: 'FR' }))
    expect(topBar().getByRole('link', { name: 'Se connecter' }).textContent).toContain('Log in')
  })
})
