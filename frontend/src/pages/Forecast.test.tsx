// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Forecast } from './Forecast'

const detail = () => screen.getByRole('region', { name: /this week|over the next/ })
const table = () => screen.getByRole('table')
const tableNames = () =>
  within(table()).getAllByRole('row').slice(1).map((row) => row.querySelector('strong')?.textContent)
// The value of one of the four tiles in the detail card, e.g. stat('Forecast') -> '81'.
const stat = (label: string) => within(detail()).getByText(label).nextElementSibling?.textContent

beforeEach(() => {
  window.scrollTo = vi.fn() as unknown as typeof window.scrollTo
})
afterEach(cleanup)

describe('Forecast page', () => {
  it('opens on the most used ingredient for this week', () => {
    render(<Forecast />)

    expect(screen.getByText('Monday, Oct 12 – Sunday, Oct 18')).toBeTruthy()
    expect(within(detail()).getByRole('heading', { name: 'Eggs this week' })).toBeTruthy()
    expect(stat('Forecast')).toBe('81 each')
    expect(stat('vs last week')).toBe('+13%')
    expect(stat('Expected busiest day')).toBe('Saturday')
    expect(stat('Order by')).toBe('Monday')
  })

  it('never shows stock on hand', () => {
    render(<Forecast />)

    expect(screen.queryByText(/in stock|on hand|short by|runs out|out of stock/i)).toBeNull()
  })

  it('switches ingredients from the top cards', () => {
    render(<Forecast />)

    fireEvent.click(within(screen.getByRole('group', { name: 'Most used ingredients' })).getByRole('button', { name: /Tomatoes/ }))

    expect(within(detail()).getByRole('heading', { name: 'Tomatoes this week' })).toBeTruthy()
    expect(stat('Forecast')).toBe('30 kg')
  })

  it('recomputes the numbers and dates for 14 and 30 days', () => {
    render(<Forecast />)

    fireEvent.click(screen.getByRole('button', { name: '14 days' }))
    expect(screen.getByText('Monday, Oct 12 – Sunday, Oct 25')).toBeTruthy()
    expect(within(detail()).getByRole('heading', { name: 'Eggs over the next 14 days' })).toBeTruthy()
    expect(stat('Forecast')).toBe('162 each')

    fireEvent.click(screen.getByRole('button', { name: '30 days' }))
    expect(screen.getByText('Monday, Oct 12 – Tuesday, Nov 10')).toBeTruthy()
    expect(screen.getByRole('img', { name: /for 30 days/ })).toBeTruthy()
  })

  it('opens the supplier order when one is available', () => {
    const onNavigate = vi.fn()
    render(<Forecast onNavigate={onNavigate} />)

    fireEvent.click(screen.getByRole('button', { name: 'View Costco order' }))

    expect(onNavigate).toHaveBeenCalledWith('orders')
  })

  it('lists every ingredient, biggest increase first, and filters them', () => {
    render(<Forecast />)

    const names = tableNames()
    expect(names).toHaveLength(12)
    expect(names[0]).toBe('Eggs')

    fireEvent.click(screen.getByRole('button', { name: 'Going up 5' }))
    expect(tableNames()).toEqual(['Eggs', 'Chicken thigh, boneless', 'Grape leaves', 'Pita', 'Greek yogurt'])
    fireEvent.click(screen.getByRole('button', { name: 'Steady 4' }))
    expect(tableNames()).toEqual(['Lamb leg', 'Tomatoes', 'Red onion', 'Ground beef'])
    fireEvent.click(screen.getByRole('button', { name: 'Going down 3' }))
    expect(tableNames()).toEqual(['Cucumbers', 'Rice', 'Feta, block'])
    fireEvent.click(screen.getByRole('button', { name: /^All/ }))

    fireEvent.change(screen.getByLabelText('Search ingredients'), { target: { value: '  LAMB ' } })
    expect(tableNames()).toEqual(['Lamb leg'])

    fireEvent.change(screen.getByLabelText('Search ingredients'), { target: { value: 'caviar' } })
    expect(screen.getByText(/No ingredients match/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Show all' }))
    expect(tableNames()).toHaveLength(12)
  })

  it('shows an ingredient from the table in the detail card', () => {
    render(<Forecast />)

    fireEvent.click(screen.getByRole('button', { name: 'Show the forecast for Greek yogurt' }))

    expect(within(detail()).getByRole('heading', { name: 'Greek yogurt this week' })).toBeTruthy()
    expect(window.scrollTo).toHaveBeenCalled()
  })

  it('compares each ingredient with last week, green when up and red when down', () => {
    render(<Forecast />)
    const row = (name: string) =>
      within(table()).getAllByRole('row').find((r) => r.querySelector('strong')?.textContent === name) as HTMLElement

    const yogurt = within(row('Greek yogurt'))
    expect(yogurt.getByText('20.7 kg')).toBeTruthy()
    expect(yogurt.getByText('22 kg')).toBeTruthy()
    expect(yogurt.getByText('▲ 1.3 kg').className).toContain('up')
    expect(yogurt.getByText('Going up')).toBeTruthy()

    const feta = within(row('Feta, block'))
    expect(feta.getByText('▼ 0.5 kg').className).toContain('down')
    expect(feta.getByText('Going down')).toBeTruthy()

    expect(within(row('Ground beef')).getByText('Steady')).toBeTruthy()
  })
})
