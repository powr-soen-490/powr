// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Home } from './Home'

const OWNER = {
  user_id: 'user-1',
  restaurant_id: 'restaurant-1',
  restaurant_name: 'Mykonos Grill',
  email: 'marco@example.com',
  role: 'owner',
}

describe('Home setup checklist', () => {
  const ALL_PAGES = new Set([
    'home',
    'orders',
    'forecast',
    'menu',
    'inventory',
    'settings',
  ] as const)
  const VENDOR = { id: 'v1', name: 'Costco' }

  // A new restaurant by default: nothing set up yet. Each option sets one step as done.
  function server({ toast = false, address = false, vendors = false, mapped = false } = {}) {
    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) => {
        const url = String(input)
        if (url.endsWith('/api/pos/toast/connection')) {
          return Promise.resolve(
            toast
              ? Response.json({ location_id: 'l1', location_name: 'Main' })
              : new Response(null, { status: 404 }),
          )
        }
        if (url.endsWith('/api/restaurant')) {
          return Promise.resolve(
            Response.json({
              id: 'restaurant-1',
              name: 'Mykonos Grill',
              address: address
                ? {
                    address_line1: '1 Main St',
                    address_line2: null,
                    city: 'Boca Raton',
                    region: 'FL',
                    postal_code: '33431',
                    country: 'US',
                  }
                : null,
              pos_connected: toast,
            }),
          )
        }
        if (url.endsWith('/api/vendors'))
          return Promise.resolve(Response.json(vendors ? [VENDOR] : []))
        if (url.endsWith('/api/menu-items')) {
          return Promise.resolve(
            Response.json({
              coverage: {
                items_total: 1,
                items_mapped: 0,
                item_share: null,
                revenue_total: '0',
                revenue_mapped: '0',
                revenue_share: null,
              },
              items: [
                {
                  id: 'a',
                  name: 'a',
                  price: null,
                  is_active: true,
                  status: mapped ? 'mapped' : 'unmapped',
                  review_reasons: [],
                  unmapped_modifiers: [],
                  revenue_90d: '10',
                  recipe_effective_from: null,
                },
              ],
            }),
          )
        }
        return Promise.resolve(new Response(null, { status: 404 }))
      }),
    )
  }

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
    localStorage.clear()
  })

  function stepsLeft() {
    return within(screen.getByRole('list', { name: 'Steps left' }))
      .getAllByRole('listitem')
      .map((step) => step.textContent)
  }

  it('lists what a new restaurant has left to set up', async () => {
    server()
    render(
      <Home user={OWNER} onNavigate={vi.fn()} enabledPages={ALL_PAGES} onOpenAddress={vi.fn()} />,
    )

    const card = within(await screen.findByRole('region', { name: 'Finish setting up POWR' }))
    expect(card.getByRole('img', { name: '0 of 5 steps done' })).toBeTruthy()
    expect(stepsLeft()).toEqual([
      'Connect Toast',
      'Add your delivery address',
      'Map your menu',
      'Add your vendors',
      'Add your first name',
    ])
    // Without the setup flow, Connect Toast goes to the Toast page.
    expect(card.getByRole('link', { name: 'Connect Toast' }).getAttribute('href')).toBe(
      '/app/settings/pos',
    )
    expect(card.queryByRole('button', { name: 'Continue setup' })).toBeNull()
  })

  it('opens the page for each step when there is no setup flow', async () => {
    server()
    const onNavigate = vi.fn()
    const onOpenAddress = vi.fn()
    render(
      <Home
        user={OWNER}
        onNavigate={onNavigate}
        enabledPages={ALL_PAGES}
        onOpenAddress={onOpenAddress}
      />,
    )

    const card = within(await screen.findByRole('region', { name: 'Finish setting up POWR' }))
    fireEvent.click(card.getByRole('button', { name: 'Add your delivery address' }))
    expect(onOpenAddress).toHaveBeenCalledTimes(1)
    fireEvent.click(card.getByRole('button', { name: 'Map your menu' }))
    expect(onNavigate).toHaveBeenLastCalledWith('menu')
    fireEvent.click(card.getByRole('button', { name: 'Add your vendors' }))
    expect(onNavigate).toHaveBeenLastCalledWith('inventory')
  })

  it('reopens the setup flow, at the step a reminder is for', async () => {
    server()
    const onNavigate = vi.fn()
    const onContinueSetup = vi.fn()
    render(
      <Home
        user={OWNER}
        onNavigate={onNavigate}
        enabledPages={ALL_PAGES}
        onOpenAddress={vi.fn()}
        onContinueSetup={onContinueSetup}
      />,
    )

    const card = within(await screen.findByRole('region', { name: 'Finish setting up POWR' }))
    fireEvent.click(card.getByRole('button', { name: 'Continue setup' }))
    expect(onContinueSetup).toHaveBeenLastCalledWith()
    fireEvent.click(card.getByRole('button', { name: 'Connect Toast' }))
    expect(onContinueSetup).toHaveBeenLastCalledWith('toast')
    fireEvent.click(card.getByRole('button', { name: 'Add your vendors' }))
    expect(onContinueSetup).toHaveBeenLastCalledWith('vendors')
    // Mapping the menu isn't in the flow: it opens Menu Mapping.
    fireEvent.click(card.getByRole('button', { name: 'Map your menu' }))
    expect(onNavigate).toHaveBeenLastCalledWith('menu')
  })

  it('offers "Continue setup" only while a step of the flow is left', async () => {
    // Everything but the menu, which is mapped on its own page, not in the flow.
    localStorage.setItem('powr.firstName.user-1', 'Marco')
    server({ toast: true, address: true, vendors: true })
    render(
      <Home
        user={OWNER}
        onNavigate={vi.fn()}
        enabledPages={ALL_PAGES}
        onOpenAddress={vi.fn()}
        onContinueSetup={vi.fn()}
      />,
    )

    const card = within(await screen.findByRole('region', { name: 'Finish setting up POWR' }))
    expect(card.getByRole('button', { name: 'Map your menu' })).toBeTruthy()
    expect(card.queryByRole('button', { name: 'Continue setup' })).toBeNull()
    localStorage.clear()
  })

  it('counts what is done and lists only what is left', async () => {
    server({ toast: true, vendors: true })
    render(
      <Home user={OWNER} onNavigate={vi.fn()} enabledPages={ALL_PAGES} onOpenAddress={vi.fn()} />,
    )

    const card = within(await screen.findByRole('region', { name: 'Finish setting up POWR' }))
    expect(card.getByRole('img', { name: '2 of 5 steps done' })).toBeTruthy()
    expect(stepsLeft()).toEqual([
      'Add your delivery address',
      'Map your menu',
      'Add your first name',
    ])
  })

  it('leaves Home once everything is set up', async () => {
    localStorage.setItem('powr.firstName.user-1', 'Marco')
    server({ toast: true, address: true, vendors: true, mapped: true })
    render(
      <Home user={OWNER} onNavigate={vi.fn()} enabledPages={ALL_PAGES} onOpenAddress={vi.fn()} />,
    )

    // Every check has answered once the menu, the last one asked, has been read.
    await waitFor(() =>
      expect(
        vi.mocked(fetch).mock.calls.some(([url]) => String(url).endsWith('/api/menu-items')),
      ).toBe(true),
    )
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(screen.queryByRole('region', { name: 'Finish setting up POWR' })).toBeNull()
  })

  it('shows the numbers as an example until Toast is connected', async () => {
    server()
    render(
      <Home user={OWNER} onNavigate={vi.fn()} enabledPages={ALL_PAGES} onOpenAddress={vi.fn()} />,
    )

    const preview = await screen.findByRole('region', { name: 'Your numbers show up here' })
    expect(within(preview).getByRole('link', { name: 'Connect Toast' }).getAttribute('href')).toBe(
      '/app/settings/pos',
    )
    expect(
      screen.getByText('Finish setting up and Home fills in with your own numbers.'),
    ).toBeTruthy()
    // The example is hidden from screen readers, and the sample tasks are left out.
    expect(screen.queryByRole('heading', { name: 'How POWR is doing' })).toBeNull()
    expect(screen.queryByText('2 orders to approve')).toBeNull()
  })

  it('shows the real tasks and numbers once Toast is connected', async () => {
    server({ toast: true })
    render(
      <Home user={OWNER} onNavigate={vi.fn()} enabledPages={ALL_PAGES} onOpenAddress={vi.fn()} />,
    )

    expect(await screen.findByText('2 orders to approve')).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'How POWR is doing' })).toBeTruthy()
    expect(screen.queryByRole('region', { name: 'Your numbers show up here' })).toBeNull()
  })

  it("leaves the owner's steps and the setup flow out for a kitchen manager", async () => {
    server()
    render(
      <Home
        user={{ ...OWNER, role: 'kitchen_manager' }}
        onNavigate={vi.fn()}
        enabledPages={ALL_PAGES}
        onOpenAddress={vi.fn()}
        onContinueSetup={vi.fn()}
      />,
    )

    const card = within(await screen.findByRole('region', { name: 'Finish setting up POWR' }))
    expect(card.getByRole('img', { name: '0 of 3 steps done' })).toBeTruthy()
    expect(stepsLeft()).toEqual(['Map your menu', 'Add your vendors', 'Add your first name'])
    expect(card.queryByRole('button', { name: 'Continue setup' })).toBeNull()
  })
})
