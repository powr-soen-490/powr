// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, render, screen, within } from '@testing-library/react'
import { act } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import i18n from '../../lib/i18n'
import fr from '../../locales/fr/landing.json'
import { LandingPage } from './LandingPage'

vi.mock('../../lib/usage', () => ({ trackEvent: vi.fn() }))

const STAT_SOURCE = 'https://refed.org/uploads/by-sector-foodservice-1.pdf'
const EULA_URL =
  'https://github.com/powr-soen-490/powr/wiki/User-consent-and-end%E2%80%90user-license-agreement'

function renderLanding() {
  return render(
    <MemoryRouter>
      <LandingPage user={null} onLoggedOut={vi.fn()} />
    </MemoryRouter>,
  )
}

function section(id: string) {
  const element = document.getElementById(id)
  if (!element) throw new Error(`No section #${id}`)
  return within(element)
}

afterEach(async () => {
  cleanup()
  await i18n.changeLanguage('en')
  localStorage.clear()
})

describe('Landing page sections', () => {
  it('shows the hero in English', () => {
    renderLanding()
    const hero = section('top')

    expect(hero.getByRole('heading', { level: 1 }).textContent).toBe(
      'Stop food waste before it’s ordered.',
    )
    expect(document.querySelector('.landing-h1-accent')?.textContent).toBe('ordered')
    expect(hero.getByRole('link', { name: 'Request access' }).getAttribute('href')).toBe('#request')
    expect(hero.getByRole('link', { name: 'See how it works' }).getAttribute('href')).toBe('#how')
    expect(hero.getAllByRole('link').map((link) => link.getAttribute('href'))).toEqual([
      '#request',
      '#how',
    ])
    expect(hero.getByText('Early access · For restaurants on Toast')).toBeTruthy()
    expect(hero.getByRole('img', { name: /Recommended orders page/ })).toBeTruthy()
    expect(
      hero.getByText('The POWR dashboard, shown with a sample restaurant and sample data.'),
    ).toBeTruthy()
  })

  it('shows the problem stat with its source', () => {
    renderLanding()

    expect(screen.getByText('11%')).toBeTruthy()
    expect(
      screen
        .getByRole('link', { name: 'ReFED, Food Waste by Sector: Foodservice (2024 data)' })
        .getAttribute('href'),
    ).toBe(STAT_SOURCE)
  })

  it('lists the three steps in order', () => {
    renderLanding()

    const steps = within(section('how').getByRole('list')).getAllByRole('heading', { level: 3 })
    expect(steps.map((step) => step.textContent)).toEqual([
      'Connect Toast',
      'Map your recipes',
      'Approve your orders',
    ])
  })

  it('shows the sections in French', async () => {
    renderLanding()

    await act(() => i18n.changeLanguage('fr'))

    const title = section('top').getByRole('heading', { level: 1 }).textContent
    expect(title).toBe(fr.hero.title.replace(/<\/?1>/g, ''))
    expect(title).not.toBe('Stop food waste before it’s ordered.')
    expect(document.querySelector('.landing-h1-accent')?.textContent).toBe('commander')
    expect(section('how').getAllByRole('heading', { level: 3 })[0].textContent).toBe(
      fr.how.steps[0].title,
    )
  })

  it('shows the four feature cards', () => {
    renderLanding()

    const titles = section('features')
      .getAllByRole('heading', { level: 3 })
      .map((heading) => heading.textContent)
    expect(titles).toEqual([
      '14-day dish forecast',
      'Recipe builder',
      'Recommended orders',
      'Vendors and prices',
    ])
  })

  it('shows real screenshots on the forecast, orders and vendors cards', () => {
    renderLanding()

    const cards = document.querySelectorAll('#features article')
    const withScreenshot = [...cards].map(
      (card) => card.querySelector('img.landing-card-shot') !== null,
    )
    expect(withScreenshot).toEqual([true, false, true, true])
  })

  it('does not promise house recipes, which are not built yet', async () => {
    renderLanding()
    expect(document.getElementById('features')?.textContent).not.toMatch(/house/i)

    await act(() => i18n.changeLanguage('fr'))

    expect(document.getElementById('features')?.textContent).not.toMatch(/maison/i)
  })

  it('lists the team by area with GitHub links only', () => {
    renderLanding()
    const about = section('about')

    const links = about.getAllByRole('link')
    expect(links).toHaveLength(18)
    for (const link of links) {
      expect(link.getAttribute('href')).toMatch(/^https:\/\/github\.com\/[A-Za-z0-9-]+$/)
    }
    expect(new Set(links.map((link) => link.getAttribute('href')))).toHaveProperty('size', 11)
    expect(about.getByRole('link', { name: /fuji2828/ }).textContent).toMatch(/Lead/)
    expect(about.getByRole('link', { name: /fuji2828/ }).getAttribute('href')).toBe(
      'https://github.com/fuji2828',
    )
    expect(about.getAllByRole('link', { name: 'dmoos42' })).toHaveLength(3)
    expect(document.getElementById('about')?.textContent).not.toMatch(/@/)
  })

  it('does not show a quote yet', () => {
    renderLanding()

    expect(document.getElementById('about')?.querySelector('blockquote')).toBeNull()
  })

  it('has the contact, GitHub and legal links in the footer', () => {
    renderLanding()
    const footer = within(screen.getByRole('contentinfo'))

    expect(footer.getByRole('link', { name: 'powrcapstone@gmail.com' }).getAttribute('href')).toBe(
      'mailto:powrcapstone@gmail.com',
    )
    expect(footer.getByRole('link', { name: 'GitHub' }).getAttribute('href')).toBe(
      'https://github.com/powr-soen-490/powr',
    )
    expect(
      footer.getByRole('link', { name: 'End-user licence agreement' }).getAttribute('href'),
    ).toBe(EULA_URL)
    expect(footer.getByRole('link', { name: 'Privacy' }).getAttribute('href')).toBe(EULA_URL)
    expect(footer.getByRole('link', { name: 'Log in' }).getAttribute('href')).toBe('/login')
    expect(
      footer.getByText('We count visits ourselves: no third-party trackers, no cookie banner.'),
    ).toBeTruthy()
  })

  it('has a request access section the top bar links to', () => {
    renderLanding()

    const heading = section('request').getByRole('heading', {
      level: 2,
      name: 'Try POWR in your kitchen.',
    })
    expect(within(heading).getByRole('img', { name: 'POWR' })).toBeTruthy()
  })
})
