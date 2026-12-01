// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Home } from './Home'

describe('Home page feature flags', () => {
  afterEach(cleanup)

  it('hides tasks and the next-orders card when their pages are disabled', () => {
    const onNavigate = vi.fn()

    render(<Home onNavigate={onNavigate} enabledPages={new Set(['home'])} />)

    expect(screen.queryByText('Needs attention')).toBeNull()
    expect(screen.queryByRole('heading', { name: 'Upcoming deliveries' })).toBeNull()
    expect(onNavigate).not.toHaveBeenCalled()
  })

  it('shows and routes only tasks whose target pages are enabled', () => {
    const onNavigate = vi.fn()

    render(<Home onNavigate={onNavigate} enabledPages={new Set(['orders'])} />)

    expect(screen.getByText('2 orders to approve')).not.toBeNull()
    expect(screen.queryByText('Busy Saturday for eggs')).toBeNull()
    expect(screen.queryByText('3 menu items not mapped')).toBeNull()
    expect(screen.queryByRole('heading', { name: 'Upcoming deliveries' })).not.toBeNull()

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

    expect(screen.queryByText('Needs attention')).toBeNull()
    expect(screen.queryByRole('heading', { name: 'Upcoming deliveries' })).toBeNull()
    expect(screen.queryByRole('heading', { name: 'How POWR is doing' })).not.toBeNull()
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
})
