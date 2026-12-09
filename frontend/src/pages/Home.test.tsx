// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import type { ReactElement } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Home } from './Home'

const OWNER = {
  user_id: 'user-1',
  restaurant_id: 'restaurant-1',
  restaurant_name: 'Mykonos Grill',
  email: 'marco@example.com',
  role: 'owner',
}

// A restaurant whose Toast is connected, so Home shows its numbers rather than the example.
async function renderHome(ui: ReactElement) {
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL) => String(input).endsWith('/api/restaurant')
    ? Promise.resolve(Response.json({ id: 'restaurant-1', name: 'Mykonos Grill', address: null, pos_connected: true }))
    : Promise.resolve(new Response(null, { status: 404 }))))
  render(ui)
  await screen.findByRole('heading', { name: 'How POWR is doing' })
}

describe('Home page feature flags', () => {
  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('hides tasks and the next-orders card when their pages are disabled', async () => {
    const onNavigate = vi.fn()

    await renderHome(<Home onNavigate={onNavigate} enabledPages={new Set(['home'])} />)

    expect(screen.queryByRole('heading', { name: /Needs attention/ })).toBeNull()
    expect(screen.queryByRole('heading', { name: "This week's orders" })).toBeNull()
    expect(onNavigate).not.toHaveBeenCalled()
  })

  it('shows and routes only tasks whose target pages are enabled', async () => {
    const onNavigate = vi.fn()

    await renderHome(<Home onNavigate={onNavigate} enabledPages={new Set(['orders'])} />)

    expect(screen.getByText('2 orders to approve')).not.toBeNull()
    expect(screen.getByRole('heading', { name: 'Needs attention, most urgent first' })).toBeTruthy()
    expect(screen.queryByText('Busy Saturday for eggs')).toBeNull()
    expect(screen.queryByText('3 menu items not mapped')).toBeNull()
    expect(screen.queryByRole('heading', { name: "This week's orders" })).not.toBeNull()

    const [taskButton, deliveriesButton] = screen.getAllByRole('button', { name: 'Review orders' })
    fireEvent.click(taskButton)

    expect(onNavigate).toHaveBeenCalledWith('orders')

    fireEvent.click(deliveriesButton)
    expect(onNavigate).toHaveBeenCalledTimes(2)

    expect(onNavigate).toHaveBeenLastCalledWith('orders')
  })

  it('hides all task and order shortcuts when no target page is enabled', async () => {
    const onNavigate = vi.fn()

    await renderHome(<Home onNavigate={onNavigate} enabledPages={new Set()} />)

    expect(screen.queryByRole('heading', { name: /Needs attention/ })).toBeNull()
    expect(screen.queryByRole('heading', { name: "This week's orders" })).toBeNull()
    expect(screen.queryByRole('heading', { name: 'How POWR is doing' })).not.toBeNull()
  })

  it("totals this week's orders and says how many wait for approval", async () => {
    await renderHome(<Home onNavigate={vi.fn()} enabledPages={new Set(['orders'])} />)

    expect(screen.getByText('3 suppliers · 1 approved, 2 waiting')).toBeTruthy()
    expect(screen.getAllByText('Waiting')).toHaveLength(2)
    expect(screen.getByText('$839')).toBeTruthy()
  })

  it('shows the eggs forecast for 14 days, or 7', async () => {
    await renderHome(<Home onNavigate={vi.fn()} enabledPages={new Set()} />)

    const chart = screen.getByRole('img', { name: /^Eggs needed each day for the next 14 days/ })
    expect(chart.children).toHaveLength(14)
    expect(chart.getAttribute('aria-label')).toContain('from 9 to 16, busiest on Friday, Saturday, Sunday')

    fireEvent.click(screen.getByRole('button', { name: '7 days' }))
    expect(screen.getByRole('img', { name: /next 7 days/ }).children).toHaveLength(7)
  })

  it('says which period the numbers compare', async () => {
    await renderHome(<Home onNavigate={vi.fn()} enabledPages={new Set()} />)

    expect(screen.getByText('Last 30 days vs previous 30')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Week' }))
    expect(screen.getByText('Last 7 days vs previous 7')).toBeTruthy()
  })

  it('sorts over-ordered ingredients by money lost and opens Vendors', async () => {
    const onNavigate = vi.fn()
    await renderHome(<Home onNavigate={onNavigate} enabledPages={new Set(['inventory'])} />)

    const rows = screen.getAllByRole('button', { name: /over-ordered/ })
    expect(rows.map((row) => row.getAttribute('aria-label')?.split(':')[0])).toEqual([
      'Lamb leg', 'Feta', 'Ground beef', 'Greek yogurt', 'Tomatoes',
    ])
    fireEvent.click(rows[0])
    expect(onNavigate).toHaveBeenCalledWith('inventory')
  })

  it('does not make over-ordered rows clickable when Vendors is off', async () => {
    await renderHome(<Home onNavigate={vi.fn()} enabledPages={new Set()} />)

    expect(screen.queryAllByRole('button', { name: /over-ordered/ })).toHaveLength(0)
    expect(screen.getByText('Most over-ordered')).toBeTruthy()
  })

  it('lists the top dishes and opens Menu Mapping from one', async () => {
    const onNavigate = vi.fn()
    await renderHome(<Home onNavigate={onNavigate} enabledPages={new Set(['menu'])} />)

    const dishes = screen.getAllByRole('button', { name: /sold,/ })
    expect(dishes[0].getAttribute('aria-label')).toBe(
      'Chicken Souvlaki Plate: 820 sold, up 12% vs last month. Open in Menu Mapping',
    )
    fireEvent.click(dishes[2])
    expect(onNavigate).toHaveBeenCalledWith('menu')
  })

  it('greets the user by first name with the restaurant name', async () => {
    localStorage.setItem('powr.firstName.user-1', 'Marco')
    await renderHome(<Home user={OWNER} onNavigate={vi.fn()} enabledPages={new Set(['settings'])} />)

    expect(screen.getByRole('heading', { level: 1 }).textContent).toMatch(/^Good (morning|afternoon|evening), Marco$/)
    expect(screen.getByText(/^Mykonos Grill · /)).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Add your first name' })).toBeNull()
    localStorage.clear()
  })

  it('greets a new user by the first name from sign-up', async () => {
    await renderHome(<Home user={{ ...OWNER, first_name: 'Marco' }} onNavigate={vi.fn()} enabledPages={new Set(['settings'])} />)

    expect(screen.getByRole('heading', { level: 1 }).textContent).toMatch(/^Good (morning|afternoon|evening), Marco$/)
    expect(screen.queryByRole('button', { name: 'Add your first name' })).toBeNull()
  })

  it('prefers the first name saved in Settings over the one from sign-up', async () => {
    localStorage.setItem('powr.firstName.user-1', 'Marc')
    await renderHome(<Home user={{ ...OWNER, first_name: 'Marco' }} onNavigate={vi.fn()} enabledPages={new Set(['settings'])} />)

    expect(screen.getByRole('heading', { level: 1 }).textContent).toMatch(/, Marc$/)
    localStorage.clear()
  })

  it('asks for a first name in the setup checklist when none is saved', async () => {
    const onNavigate = vi.fn()
    await renderHome(<Home user={OWNER} onNavigate={onNavigate} enabledPages={new Set(['settings'])} />)

    expect(screen.getByRole('heading', { level: 1 }).textContent).toMatch(/^Good (morning|afternoon|evening)$/)
    fireEvent.click(await screen.findByRole('button', { name: 'Add your first name' }))
    expect(onNavigate).toHaveBeenCalledWith('settings')
  })
})

describe('Home menu mapping step', () => {
  const item = (id: string, status: string, isActive = true) => ({
    id, name: id, price: null, is_active: isActive, status, review_reasons: [], unmapped_modifiers: [],
    revenue_90d: '10', recipe_effective_from: null,
  })

  function menu(items: ReturnType<typeof item>[], revenueShare: string | null) {
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL) => {
      const url = String(input)
      if (url.endsWith('/api/restaurant')) {
        return Promise.resolve(Response.json({ id: 'restaurant-1', name: 'Mykonos Grill', address: null, pos_connected: true }))
      }
      return url.endsWith('/api/menu-items')
        ? Promise.resolve(Response.json({
          coverage: { items_total: items.length, items_mapped: 0, item_share: null, revenue_total: '0', revenue_mapped: '0', revenue_share: revenueShare },
          items,
        }))
        : Promise.resolve(new Response(null, { status: 404 }))
    }))
  }

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('counts unmapped dishes the same way as Menu Mapping, removed ones included', async () => {
    menu([item('a', 'unmapped'), item('b', 'unmapped'), item('c', 'mapped'), item('d', 'unmapped', false)], '0.25')
    render(<Home onNavigate={vi.fn()} enabledPages={new Set(['menu'])} />)

    const step = await screen.findByRole('button', { name: 'Map your menu' })
    expect(step.getAttribute('title')).toBe("3 menu items not mapped. They make 75% of your sales, which the forecast can't count yet")
  })

  it('shows no setup checklist once every dish is mapped', async () => {
    menu([item('a', 'mapped')], '1')
    render(<Home onNavigate={vi.fn()} enabledPages={new Set(['menu'])} />)

    await screen.findByRole('heading', { name: 'How POWR is doing' })
    await new Promise((resolve) => setTimeout(resolve, 0))
    expect(screen.queryByText(/menu items? not mapped/)).toBeNull()
    expect(screen.queryByRole('heading', { name: 'Finish setting up POWR' })).toBeNull()
  })
})

describe('Home setup checklist', () => {
  const ALL_PAGES = new Set(['home', 'orders', 'forecast', 'menu', 'inventory', 'settings'] as const)
  const VENDOR = { id: 'v1', name: 'Costco' }

  // A new restaurant by default: nothing set up yet. Each option sets one step as done.
  function server({ toast = false, address = false, vendors = false, mapped = false } = {}) {
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL) => {
      const url = String(input)
      if (url.endsWith('/api/pos/toast/connection')) {
        return Promise.resolve(toast
          ? Response.json({ location_id: 'l1', location_name: 'Main' })
          : new Response(null, { status: 404 }))
      }
      if (url.endsWith('/api/restaurant')) {
        return Promise.resolve(Response.json({
          id: 'restaurant-1',
          name: 'Mykonos Grill',
          address: address ? { address_line1: '1 Main St', address_line2: null, city: 'Boca Raton', region: 'FL', postal_code: '33431', country: 'US' } : null,
          pos_connected: toast,
        }))
      }
      if (url.endsWith('/api/vendors')) return Promise.resolve(Response.json(vendors ? [VENDOR] : []))
      if (url.endsWith('/api/menu-items')) {
        return Promise.resolve(Response.json({
          coverage: { items_total: 1, items_mapped: 0, item_share: null, revenue_total: '0', revenue_mapped: '0', revenue_share: null },
          items: [{ id: 'a', name: 'a', price: null, is_active: true, status: mapped ? 'mapped' : 'unmapped', review_reasons: [], unmapped_modifiers: [], revenue_90d: '10', recipe_effective_from: null }],
        }))
      }
      return Promise.resolve(new Response(null, { status: 404 }))
    }))
  }

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
    localStorage.clear()
  })

  function stepsLeft() {
    return within(screen.getByRole('list', { name: 'Steps left' })).getAllByRole('listitem').map((step) => step.textContent)
  }

  it('lists what a new restaurant has left to set up', async () => {
    server()
    render(<Home user={OWNER} onNavigate={vi.fn()} enabledPages={ALL_PAGES} onOpenAddress={vi.fn()} />)

    const card = within(await screen.findByRole('region', { name: 'Finish setting up POWR' }))
    expect(card.getByRole('img', { name: '0 of 5 steps done' })).toBeTruthy()
    expect(stepsLeft()).toEqual(['Connect Toast', 'Add your delivery address', 'Map your menu', 'Add your vendors', 'Add your first name'])
    // Without the setup flow, Connect Toast goes to the Toast page.
    expect(card.getByRole('link', { name: 'Connect Toast' }).getAttribute('href')).toBe('/app/settings/pos')
    expect(card.queryByRole('button', { name: 'Continue setup' })).toBeNull()
  })

  it('opens the page for each step when there is no setup flow', async () => {
    server()
    const onNavigate = vi.fn()
    const onOpenAddress = vi.fn()
    render(<Home user={OWNER} onNavigate={onNavigate} enabledPages={ALL_PAGES} onOpenAddress={onOpenAddress} />)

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
    render(<Home user={OWNER} onNavigate={onNavigate} enabledPages={ALL_PAGES} onOpenAddress={vi.fn()} onContinueSetup={onContinueSetup} />)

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
    render(<Home user={OWNER} onNavigate={vi.fn()} enabledPages={ALL_PAGES} onOpenAddress={vi.fn()} onContinueSetup={vi.fn()} />)

    const card = within(await screen.findByRole('region', { name: 'Finish setting up POWR' }))
    expect(card.getByRole('button', { name: 'Map your menu' })).toBeTruthy()
    expect(card.queryByRole('button', { name: 'Continue setup' })).toBeNull()
    localStorage.clear()
  })

  it('counts what is done and lists only what is left', async () => {
    server({ toast: true, vendors: true })
    render(<Home user={OWNER} onNavigate={vi.fn()} enabledPages={ALL_PAGES} onOpenAddress={vi.fn()} />)

    const card = within(await screen.findByRole('region', { name: 'Finish setting up POWR' }))
    expect(card.getByRole('img', { name: '2 of 5 steps done' })).toBeTruthy()
    expect(stepsLeft()).toEqual(['Add your delivery address', 'Map your menu', 'Add your first name'])
  })

  it('leaves Home once everything is set up', async () => {
    localStorage.setItem('powr.firstName.user-1', 'Marco')
    server({ toast: true, address: true, vendors: true, mapped: true })
    render(<Home user={OWNER} onNavigate={vi.fn()} enabledPages={ALL_PAGES} onOpenAddress={vi.fn()} />)

    // Every check has answered once the menu, the last one asked, has been read.
    await waitFor(() => expect(vi.mocked(fetch).mock.calls.some(([url]) => String(url).endsWith('/api/menu-items'))).toBe(true))
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(screen.queryByRole('region', { name: 'Finish setting up POWR' })).toBeNull()
  })

  it('shows the numbers as an example until Toast is connected', async () => {
    server()
    render(<Home user={OWNER} onNavigate={vi.fn()} enabledPages={ALL_PAGES} onOpenAddress={vi.fn()} />)

    const preview = await screen.findByRole('region', { name: 'Your numbers show up here' })
    expect(within(preview).getByRole('link', { name: 'Connect Toast' }).getAttribute('href')).toBe('/app/settings/pos')
    expect(screen.getByText('Finish setting up and Home fills in with your own numbers.')).toBeTruthy()
    // The example is hidden from screen readers, and the sample tasks are left out.
    expect(screen.queryByRole('heading', { name: 'How POWR is doing' })).toBeNull()
    expect(screen.queryByText('2 orders to approve')).toBeNull()
  })

  it('shows the real tasks and numbers once Toast is connected', async () => {
    server({ toast: true })
    render(<Home user={OWNER} onNavigate={vi.fn()} enabledPages={ALL_PAGES} onOpenAddress={vi.fn()} />)

    expect(await screen.findByText('2 orders to approve')).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'How POWR is doing' })).toBeTruthy()
    expect(screen.queryByRole('region', { name: 'Your numbers show up here' })).toBeNull()
  })

  it("leaves the owner's steps and the setup flow out for a kitchen manager", async () => {
    server()
    render(<Home user={{ ...OWNER, role: 'kitchen_manager' }} onNavigate={vi.fn()} enabledPages={ALL_PAGES} onOpenAddress={vi.fn()} onContinueSetup={vi.fn()} />)

    const card = within(await screen.findByRole('region', { name: 'Finish setting up POWR' }))
    expect(card.getByRole('img', { name: '0 of 3 steps done' })).toBeTruthy()
    expect(stepsLeft()).toEqual(['Map your menu', 'Add your vendors', 'Add your first name'])
    expect(card.queryByRole('button', { name: 'Continue setup' })).toBeNull()
  })
})
