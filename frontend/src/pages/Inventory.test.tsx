// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ToastProvider } from '../components/Toast'
import { MockDataProvider } from '../mocks/MockDataProvider'
import { Inventory } from './Inventory'

function renderVendors() {
  return render(
    <MockDataProvider>
      <ToastProvider>
        <Inventory />
      </ToastProvider>
    </MockDataProvider>,
  )
}

const itemRows = () => within(screen.getByRole('table')).getAllByRole('row').slice(1)
const rowFor = (name: string) =>
  itemRows().find((row) => row.querySelector('strong')?.textContent === name) as HTMLElement

beforeEach(() => {
  // Signed out in tests: the page keeps its mock vendors.
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 401 })))
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('Vendors page', () => {
  it('never shows stock', () => {
    renderVendors()

    expect(screen.queryByText(/in stock|running low|stock worth|counted/i)).toBeNull()
  })

  it('summarises what blocks ordering and when the next order is due', () => {
    renderVendors()

    expect(screen.getByText('2 items missing details')).toBeTruthy()
    expect(screen.getByText('Next order due Monday')).toBeTruthy()
    expect(screen.getByText('12 of 14 items ready to order')).toBeTruthy()
  })

  it('shows only the incomplete items from the summary card', () => {
    renderVendors()

    fireEvent.click(screen.getByRole('button', { name: /2 items missing details/ }))

    expect(itemRows().map((row) => row.querySelector('strong')?.textContent)).toEqual([
      'Grape leaves',
      'Lemon',
    ])
  })

  it('offers to add each missing detail and opens the item to fill it in', () => {
    renderVendors()
    const grapeLeaves = within(rowFor('Grape leaves'))

    expect(grapeLeaves.getByText('Missing details')).toBeTruthy()
    expect(grapeLeaves.getByText('Jar · 1 kg')).toBeTruthy()
    fireEvent.click(grapeLeaves.getByRole('button', { name: 'Add price' }))

    expect(screen.getByRole('dialog')).toBeTruthy()
  })

  it('searches the items and clears the filters when nothing matches', () => {
    renderVendors()
    const search = screen.getByLabelText('Search items')

    fireEvent.change(search, { target: { value: 'grape' } })
    expect(itemRows().map((row) => row.querySelector('strong')?.textContent)).toEqual([
      'Grape leaves',
    ])

    fireEvent.change(search, { target: { value: 'no such item' } })
    expect(screen.getByText(/No items match your filters/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }))

    expect((search as HTMLInputElement).value).toBe('')
    expect(itemRows()).toHaveLength(14)
  })

  it('shows pack, price and delivery for a complete item', () => {
    renderVendors()
    const chicken = within(rowFor('Chicken thigh, boneless'))

    expect(chicken.getByText('Costco')).toBeTruthy()
    expect(chicken.getByText('Case · 5 kg')).toBeTruthy()
    expect(chicken.getByText('$5.40/kg')).toBeTruthy()
    expect(chicken.getByText('2 days')).toBeTruthy()
    expect(chicken.getByRole('button', { name: 'Edit Chicken thigh, boneless' })).toBeTruthy()
  })

  it('describes each vendor by delivery time and item count', async () => {
    renderVendors()

    // Skeletons show until the saved vendors have answered.
    expect(await screen.findByText('Arrives in 2 days · 6 items')).toBeTruthy()
    expect(screen.getAllByText('Arrives in 1 day · 3 items')).toHaveLength(2)
  })
})
