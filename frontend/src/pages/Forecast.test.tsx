// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { MockDataProvider } from '../mocks/MockDataProvider'
import { Forecast } from './Forecast'

function renderForecast() {
  return render(
    <MockDataProvider>
      <Forecast />
    </MockDataProvider>,
  )
}

/** Ingredient names in the "All ingredients" table, top to bottom. */
function tableNames(): string[] {
  const table = screen.getByRole('table')
  return within(table)
    .getAllByRole('row')
    .slice(1)
    .map((row) => within(row).getAllByRole('cell')[0].textContent ?? '')
}

function rowFor(name: string): HTMLElement {
  const row = within(screen.getByRole('table'))
    .getAllByRole('row')
    .find((candidate) => within(candidate).queryAllByRole('cell')[0]?.textContent === name)
  if (!row) throw new Error(`no row for ${name}`)
  return row
}

describe('Forecast page', () => {
  afterEach(cleanup)

  it('lists every ingredient by name with its stock, forecast, difference and status', () => {
    renderForecast()

    const names = tableNames()
    expect(names).toEqual([...names].sort((a, b) => a.localeCompare(b)))
    expect(within(rowFor('Eggs')).getByText('-21 each')).toBeTruthy()
    expect(within(rowFor('Eggs')).getByText('Below forecast')).toBeTruthy()
    expect(within(rowFor('Chicken thigh, boneless')).getByText('Sufficient')).toBeTruthy()
    expect(within(rowFor('Lamb leg')).getByText('+2 kg')).toBeTruthy()
    expect(within(rowFor('Lemon')).getByText('Out of stock')).toBeTruthy()
  })

  it('sorts by stock and by the difference between stock and forecast', () => {
    renderForecast()
    const sort = screen.getByLabelText('Sort by')

    fireEvent.change(sort, { target: { value: 'stock' } })
    expect(tableNames()[0]).toBe('Pita')

    fireEvent.change(sort, { target: { value: 'difference-asc' } })
    expect(tableNames()[0]).toBe('Pita')
    expect(tableNames().at(-1)).toBe('Lamb leg')

    fireEvent.change(sort, { target: { value: 'difference-desc' } })
    expect(tableNames()[0]).toBe('Lamb leg')
  })

  it('filters by name and offers to clear filters when nothing matches', () => {
    renderForecast()
    const search = screen.getByLabelText('Search items')

    fireEvent.change(search, { target: { value: '  FETA ' } })
    expect(tableNames()).toEqual(['Feta, block'])

    fireEvent.change(search, { target: { value: 'caviar' } })
    expect(tableNames()).toEqual([])
    expect(screen.getByText(/No ingredients match your filters/)).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }))
    expect(screen.getByLabelText<HTMLInputElement>('Search items').value).toBe('')
    expect(screen.getByLabelText<HTMLSelectElement>('Sort by').value).toBe('difference-asc')
    expect(tableNames()[0]).toBe('Pita')
  })

  it('opens a top item forecast and recomputes it for each timeframe', () => {
    renderForecast()
    const eggs = within(screen.getByRole('region', { name: 'Top forecast ingredients' })).getByRole(
      'button',
      { name: /Eggs/ },
    )

    fireEvent.click(eggs)
    expect(eggs.getAttribute('aria-expanded')).toBe('true')
    expect(screen.getByText('Next 7 days · each · Current stock: 60 each')).toBeTruthy()
    expect(screen.getByText('83 each')).toBeTruthy()
    expect(screen.getByText('23 each')).toBeTruthy()

    fireEvent.change(screen.getByLabelText('Timeframe'), { target: { value: '14' } })
    expect(screen.getByText(/^Next 14 days/)).toBeTruthy()
    expect(screen.getByText('162 each')).toBeTruthy()
    expect(screen.getByRole('img', { name: 'Egg forecast by day' }).getAttribute('class')).toBe(
      'forecast-chart',
    )

    fireEvent.change(screen.getByLabelText('Timeframe'), { target: { value: '31' } })
    expect(screen.getByText(/^Next 31 days/)).toBeTruthy()
    expect(screen.getByRole('img', { name: 'Egg forecast by day' }).getAttribute('class')).toBe(
      'forecast-chart forecast-chart-wide',
    )

    fireEvent.click(eggs)
    expect(eggs.getAttribute('aria-expanded')).toBe('false')
    expect(screen.queryByText(/^Next 31 days/)).toBeNull()
  })

  it('expands and collapses an ingredient row in the table', () => {
    renderForecast()

    fireEvent.click(screen.getByRole('button', { name: 'Expand forecast for Feta, block' }))
    expect(screen.getByText('Next 7 days · kg · Current stock: 2 kg')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Collapse forecast for Feta, block' }))
    expect(screen.queryByText('Next 7 days · kg · Current stock: 2 kg')).toBeNull()
  })
})
