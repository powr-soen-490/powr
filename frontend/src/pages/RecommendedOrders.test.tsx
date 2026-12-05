// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { RecommendedOrders } from './RecommendedOrders'

// A browser without "reduce motion", so approving plays: each order is ticked off in turn.
function motionOn(reduce = false) {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: reduce && query.includes('reduce'),
    media: query,
    addEventListener: () => {},
    removeEventListener: () => {},
    addListener: () => {},
    removeListener: () => {},
  }))
}

beforeEach(() => motionOn())
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const orderCard = () => screen.getByRole('region', { name: /^(Costco|IGA|Maxi)$/ })
const supplier = (name: string) => screen.getByRole('button', { name: new RegExp(`^${name}`) })

describe('Recommended orders', () => {
  it('shows the week total and opens the first supplier', () => {
    render(<RecommendedOrders />)

    expect(screen.getByText('3 orders · 2 waiting approval')).toBeTruthy()
    expect(screen.getByText('$839')).toBeTruthy()
    expect(within(orderCard()).getByRole('heading', { name: 'Costco' })).toBeTruthy()
    expect(within(orderCard()).getByText('Meets the order minimum')).toBeTruthy()
  })

  it('shows how each pack price changed since last week', () => {
    render(<RecommendedOrders />)
    const card = within(orderCard())

    expect(card.getByText('Price +3.8% vs last week', { exact: false }).className).toContain('up')
    expect(card.getByText('Price −5.2% vs last week', { exact: false }).className).toContain('down')
    expect(card.getByText('— No price last week')).toBeTruthy() // Ground beef has no price from last week
  })

  it('never shows stock on hand', () => {
    render(<RecommendedOrders />)

    expect(screen.queryByText(/on hand/i)).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'By ingredient' }))
    expect(screen.queryByText(/on hand/i)).toBeNull()
  })

  it('updates the totals when a quantity changes, and resets to the suggestion', () => {
    render(<RecommendedOrders />)
    const chicken = screen.getByRole('spinbutton', { name: 'cases of Chicken thigh, boneless' })

    fireEvent.change(chicken, { target: { value: '8' } })

    expect(within(orderCard()).getByText('You changed it (was 7)')).toBeTruthy()
    expect(within(orderCard()).getByText('$461')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Reset to suggested' }))

    expect((chicken as HTMLInputElement).value).toBe('7')
    expect(within(orderCard()).getByText('Suggested 7 cases')).toBeTruthy()
    // Lamb goes back to its suggested 2 cases too, which takes Costco under its minimum.
    expect(within(orderCard()).getByText('$379')).toBeTruthy()
    expect(within(orderCard()).getByText('$21 below the $400 minimum')).toBeTruthy()
  })

  it('warns when an order is below the supplier minimum', () => {
    render(<RecommendedOrders />)

    fireEvent.click(supplier('IGA'))

    expect(within(orderCard()).getByText('$38 below the $350 minimum')).toBeTruthy()
    expect(within(supplier('IGA')).getByText('Below minimum')).toBeTruthy()
  })

  it('locks an order once it is approved', async () => {
    render(<RecommendedOrders />)

    fireEvent.click(screen.getByRole('button', { name: 'Approve order' }))

    // The order is ticked off in place: "Approving…", then its check mark.
    expect(within(supplier('Costco')).getByText('Approving…')).toBeTruthy()
    await waitFor(() => expect(screen.getByRole('status').textContent).toBe('1 order approved'))
    expect(within(supplier('Costco')).getByText('Approved')).toBeTruthy()
    expect(within(orderCard()).getByText('Approved · locked')).toBeTruthy()
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(screen.queryByRole('spinbutton')).toBeNull()
    expect(screen.getByText('3 orders · 1 waiting approval')).toBeTruthy()
  })

  it('approves all orders from the supplier summary', async () => {
    render(<RecommendedOrders />)

    fireEvent.click(screen.getByRole('button', { name: 'Approve all orders' }))

    // No popup: each supplier is ticked off in turn while the button waits.
    expect(screen.queryByRole('dialog')).toBeNull()
    expect((screen.getByRole('button', { name: 'Approving…' }) as HTMLButtonElement).disabled).toBe(true)
    await waitFor(() => expect(screen.getByRole('status').textContent).toBe('2 orders approved'), { timeout: 3000 })
    expect(screen.getByText('3 orders · 0 waiting approval')).toBeTruthy()
    expect(within(supplier('IGA')).getByText('Approved')).toBeTruthy()
    expect((screen.getByRole('button', { name: 'All orders approved' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('lists every ingredient and approves all orders at once', async () => {
    render(<RecommendedOrders />)
    fireEvent.click(screen.getByRole('button', { name: 'By ingredient' }))

    expect(screen.getByText('7 ingredients from 3 suppliers')).toBeTruthy()
    expect(screen.getByText('IGA is $38 below its $350 minimum')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Approve all orders' }))

    // Costco and IGA are ticked off in place (Maxi was already approved).
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(screen.getAllByText('Approving…').length).toBeGreaterThan(0)
    await waitFor(() => expect(screen.getByRole('status').textContent).toBe('2 orders approved'), { timeout: 3000 })
    expect(screen.queryByRole('spinbutton')).toBeNull()
    expect((screen.getByRole('button', { name: 'All orders approved' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('approves all at once with "reduce motion" on', () => {
    motionOn(true)
    render(<RecommendedOrders />)

    fireEvent.click(screen.getByRole('button', { name: 'Approve all orders' }))

    expect(screen.getByRole('status').textContent).toBe('2 orders approved')
    expect(screen.getByText('3 orders · 0 waiting approval')).toBeTruthy()
    expect(screen.queryByText('Approving…')).toBeNull()
  })
})
