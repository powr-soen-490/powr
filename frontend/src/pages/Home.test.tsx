// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Home } from './Home'

const OWNER = {
  user_id: 'user-1',
  restaurant_id: 'restaurant-1',
  restaurant_name: 'Mykonos Grill',
  email: 'marco@example.com',
  role: 'owner',
}

describe('Home page feature flags', () => {
  afterEach(cleanup)

  it('hides tasks and the next-orders card when their pages are disabled', () => {
    const onNavigate = vi.fn()

    render(<Home onNavigate={onNavigate} enabledPages={new Set(['home'])} />)

    expect(screen.queryByRole('heading', { name: /Needs attention/ })).toBeNull()
    expect(screen.queryByRole('heading', { name: "This week's orders" })).toBeNull()
    expect(onNavigate).not.toHaveBeenCalled()
  })

  it('shows and routes only tasks whose target pages are enabled', () => {
    const onNavigate = vi.fn()

    render(<Home onNavigate={onNavigate} enabledPages={new Set(['orders'])} />)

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

  it('hides all task and order shortcuts when no target page is enabled', () => {
    const onNavigate = vi.fn()

    render(<Home onNavigate={onNavigate} enabledPages={new Set()} />)

    expect(screen.queryByRole('heading', { name: /Needs attention/ })).toBeNull()
    expect(screen.queryByRole('heading', { name: "This week's orders" })).toBeNull()
    expect(screen.queryByRole('heading', { name: 'How POWR is doing' })).not.toBeNull()
  })

  it("totals this week's orders and says how many wait for approval", () => {
    render(<Home onNavigate={vi.fn()} enabledPages={new Set(['orders'])} />)

    expect(screen.getByText('3 suppliers · 1 approved, 2 waiting')).toBeTruthy()
    expect(screen.getAllByText('Waiting')).toHaveLength(2)
    expect(screen.getByText('$839')).toBeTruthy()
  })

  it('shows the eggs forecast for 14 days, or 7', () => {
    render(<Home onNavigate={vi.fn()} enabledPages={new Set()} />)

    const chart = screen.getByRole('img', { name: /^Eggs needed each day for the next 14 days/ })
    expect(chart.children).toHaveLength(14)
    expect(chart.getAttribute('aria-label')).toContain('from 9 to 16, busiest on Friday, Saturday, Sunday')

    fireEvent.click(screen.getByRole('button', { name: '7 days' }))
    expect(screen.getByRole('img', { name: /next 7 days/ }).children).toHaveLength(7)
  })

  it('says which period the numbers compare', () => {
    render(<Home onNavigate={vi.fn()} enabledPages={new Set()} />)

    expect(screen.getByText('Last 30 days vs previous 30')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Week' }))
    expect(screen.getByText('Last 7 days vs previous 7')).toBeTruthy()
  })

  it('sorts over-ordered ingredients by money lost and opens Vendors', () => {
    const onNavigate = vi.fn()
    render(<Home onNavigate={onNavigate} enabledPages={new Set(['inventory'])} />)

    const rows = screen.getAllByRole('button', { name: /over-ordered/ })
    expect(rows.map((row) => row.getAttribute('aria-label')?.split(':')[0])).toEqual([
      'Lamb leg', 'Feta', 'Ground beef', 'Greek yogurt', 'Tomatoes',
    ])
    fireEvent.click(rows[0])
    expect(onNavigate).toHaveBeenCalledWith('inventory')
  })

  it('does not make over-ordered rows clickable when Vendors is off', () => {
    render(<Home onNavigate={vi.fn()} enabledPages={new Set()} />)

    expect(screen.queryAllByRole('button', { name: /over-ordered/ })).toHaveLength(0)
    expect(screen.getByText('Most over-ordered')).toBeTruthy()
  })

  it('lists the top dishes and opens Menu Mapping from one', () => {
    const onNavigate = vi.fn()
    render(<Home onNavigate={onNavigate} enabledPages={new Set(['menu'])} />)

    const dishes = screen.getAllByRole('button', { name: /sold,/ })
    expect(dishes[0].getAttribute('aria-label')).toBe(
      'Chicken Souvlaki Plate: 820 sold, up 12% vs last month. Open in Menu Mapping',
    )
    fireEvent.click(dishes[2])
    expect(onNavigate).toHaveBeenCalledWith('menu')
  })

  it('greets the user by first name with the restaurant name', () => {
    localStorage.setItem('powr.firstName.user-1', 'Marco')
    render(<Home user={OWNER} onNavigate={vi.fn()} enabledPages={new Set(['settings'])} />)

    expect(screen.getByRole('heading', { level: 1 }).textContent).toMatch(/^Good (morning|afternoon|evening), Marco$/)
    expect(screen.getByText(/^Mykonos Grill · /)).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Add your first name' })).toBeNull()
    localStorage.clear()
  })

  it('asks for a first name when none is saved', () => {
    const onNavigate = vi.fn()
    render(<Home user={OWNER} onNavigate={onNavigate} enabledPages={new Set(['settings'])} />)

    expect(screen.getByRole('heading', { level: 1 }).textContent).toMatch(/^Good (morning|afternoon|evening)$/)
    fireEvent.click(screen.getByRole('button', { name: 'Add your first name' }))
    expect(onNavigate).toHaveBeenCalledWith('settings')
  })
})

describe('Home menu mapping task', () => {
  const item = (id: string, status: string, isActive = true) => ({
    id, name: id, price: null, is_active: isActive, status, review_reasons: [], unmapped_modifiers: [],
    revenue_90d: '10', recipe_effective_from: null,
  })

  function menu(items: ReturnType<typeof item>[], revenueShare: string | null) {
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL) => String(input).endsWith('/api/menu-items')
      ? Promise.resolve(Response.json({
        coverage: { items_total: items.length, items_mapped: 0, item_share: null, revenue_total: '0', revenue_mapped: '0', revenue_share: revenueShare },
        items,
      }))
      : Promise.resolve(new Response(null, { status: 404 }))))
  }

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('counts unmapped dishes the same way as Menu Mapping, removed ones included', async () => {
    menu([item('a', 'unmapped'), item('b', 'unmapped'), item('c', 'mapped'), item('d', 'unmapped', false)], '0.25')
    render(<Home onNavigate={vi.fn()} enabledPages={new Set(['menu'])} />)

    expect(await screen.findByText('3 menu items not mapped')).toBeTruthy()
    expect(screen.getByText("They make 75% of your sales, which the forecast can't count yet")).toBeTruthy()
  })

  it('shows no mapping task once every dish is mapped', async () => {
    menu([item('a', 'mapped')], '1')
    render(<Home onNavigate={vi.fn()} enabledPages={new Set(['menu'])} />)

    await screen.findByRole('heading', { name: 'How POWR is doing' })
    await new Promise((resolve) => setTimeout(resolve, 0))
    expect(screen.queryByText(/menu items? not mapped/)).toBeNull()
  })
})
