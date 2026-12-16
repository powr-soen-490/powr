// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { UsageOverview } from '../api/usage'
import { Forecast } from './Forecast'
import { LOW_COVERAGE, OVERVIEW } from './forecast/usageFixture'

const detail = () => screen.getByRole('region', { name: /this week|over the next/ })
const table = () => screen.getByRole('table')
const tableNames = () =>
  within(table())
    .getAllByRole('row')
    .slice(1)
    .map((row) => row.querySelector('strong')?.textContent)
const stat = (label: string) => within(detail()).getByText(label).nextElementSibling?.textContent
const row = (name: string) =>
  within(table())
    .getAllByRole('row')
    .find((r) => r.querySelector('strong')?.textContent === name) as HTMLElement

// The backend: GET /api/usage answers with `overview`; the dish forecast has none yet.
function serve(overview: UsageOverview | 'error' = OVERVIEW) {
  const fetch = vi.fn((url: string) => {
    if (url === '/api/usage') {
      return Promise.resolve(
        overview === 'error'
          ? Response.json({ detail: 'boom' }, { status: 500 })
          : Response.json(overview),
      )
    }
    return Promise.resolve(Response.json(null))
  })
  vi.stubGlobal('fetch', fetch)
  return fetch
}

async function open(props: Parameters<typeof Forecast>[0] = {}) {
  render(<Forecast {...props} />)
  await screen.findByRole('region', { name: /this week|over the next/ })
}

beforeEach(() => {
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
  serve()
})
afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('Forecast page', () => {
  it('opens on the most needed ingredient for the week after the last import', async () => {
    await open()
    expect(screen.getByText('Thursday, Dec 10 – Wednesday, Dec 16')).toBeTruthy()
    expect(screen.queryByText(/sample data/)).toBeNull()
    expect(within(detail()).getByRole('heading', { name: 'Feta this week' })).toBeTruthy()
    expect(stat('Forecast')).toBe('8 kg')
    expect(stat('vs last 7 days')).toBe('+14%')
    expect(stat('Last 7 days')).toBe('7 kg')
    expect(stat('Expected busiest day')).toBe('Sunday')
    expect(within(detail()).getByText(/Horiatiki salad 24 kg · Gyro plate 6 kg/)).toBeTruthy()
  })

  it('shows grams as kg, millilitres as L and counts as each, and never stock or suppliers', async () => {
    await open()
    expect(within(row('Olive oil')).getByText('4 L')).toBeTruthy()
    expect(within(row('Pita')).getByText('160 each')).toBeTruthy()
    expect(screen.queryByText(/in stock|on hand|short by|runs out|order by/i)).toBeNull()
  })

  it('switches ingredients from the top cards', async () => {
    await open()
    const cards = within(screen.getByRole('group', { name: 'Most used ingredients' }))
    expect(cards.getAllByRole('button')).toHaveLength(4)
    fireEvent.click(cards.getByRole('button', { name: /Lamb leg/ }))
    expect(within(detail()).getByRole('heading', { name: 'Lamb leg this week' })).toBeTruthy()
    expect(stat('vs last 7 days')).toBe('New')
    expect(stat('Expected busiest day')).toBe('Tuesday')
    expect(cards.getByText('New: none used last 7 days')).toBeTruthy()
  })

  it('offers 7 and 14 days and recomputes the numbers and dates', async () => {
    await open()
    expect(screen.queryByRole('button', { name: '30 days' })).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: '14 days' }))
    expect(screen.getByText('Thursday, Dec 10 – Wednesday, Dec 23')).toBeTruthy()
    expect(
      within(detail()).getByRole('heading', { name: 'Feta over the next 14 days' }),
    ).toBeTruthy()
    expect(stat('Forecast')).toBe('15 kg')
    expect(stat('vs last 14 days')).toBe('+7%')
    expect(screen.getByRole('img', { name: /for 14 days/ })).toBeTruthy()
  })

  it('lists every ingredient, biggest increase first, and filters them', async () => {
    await open()
    expect(tableNames()).toEqual(['Lamb leg', 'Feta', 'Pita', 'Olive oil'])
    fireEvent.click(screen.getByRole('button', { name: 'Going up 2' }))
    expect(tableNames()).toEqual(['Lamb leg', 'Feta'])
    fireEvent.click(screen.getByRole('button', { name: 'Steady 1' }))
    expect(tableNames()).toEqual(['Pita'])
    fireEvent.click(screen.getByRole('button', { name: 'Going down 1' }))
    expect(tableNames()).toEqual(['Olive oil'])
    fireEvent.click(screen.getByRole('button', { name: /^All/ }))
    fireEvent.change(screen.getByLabelText('Search ingredients'), { target: { value: '  FETA ' } })
    expect(tableNames()).toEqual(['Feta'])
    fireEvent.change(screen.getByLabelText('Search ingredients'), { target: { value: 'caviar' } })
    expect(screen.getByText(/No ingredients match/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Show all' }))
    expect(tableNames()).toHaveLength(4)
  })

  it('charts the last 30 days as bars, then the forecast as a line inside its likely range', async () => {
    await open()
    const chart = screen.getByRole('img', {
      name: /used per day over the last 30 days, then the forecast for 7 days, busiest on Sunday/,
    })
    expect(chart.querySelectorAll('rect.past')).toHaveLength(30)
    expect(chart.querySelector('rect.past title')?.textContent).toBe('Nov 10: 1 kg used')
    expect(chart.querySelectorAll('circle.fc-point')).toHaveLength(7)
    expect(chart.querySelector('circle.busy title')?.textContent).toBe(
      'Dec 13: 2 kg expected (1.2 kg to 2.8 kg)',
    )
    expect(screen.getByTestId('forecast-band').getAttribute('points')?.split(' ')).toHaveLength(14)
    expect(within(chart).getByText('Next 7 days')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: '14 days' }))
    expect(
      screen.getByRole('img', { name: /forecast for 14 days/ }).querySelectorAll('circle.fc-point'),
    ).toHaveLength(14)
  })

  it('shows an ingredient from the table in the detail card', async () => {
    await open()
    fireEvent.click(screen.getByRole('button', { name: 'Show the forecast for Pita' }))
    expect(within(detail()).getByRole('heading', { name: 'Pita this week' })).toBeTruthy()
    expect(window.scrollTo).toHaveBeenCalled()
  })

  it('compares each ingredient with the last days, green when up and red when down', async () => {
    await open()
    const feta = within(row('Feta'))
    expect(feta.getByText('▲ 1 kg').className).toContain('up')
    expect(feta.getByText('Going up')).toBeTruthy()
    const oil = within(row('Olive oil'))
    expect(oil.getByText('4.2 L')).toBeTruthy()
    expect(oil.getByText('▼ 0.2 L').className).toContain('down')
    expect(oil.getByText('Going down')).toBeTruthy()
    expect(within(row('Pita')).getByText('Steady')).toBeTruthy()
  })

  it('opens dish forecasts and returns without losing the ingredient view', async () => {
    const fetch = serve()
    await open()
    fireEvent.click(screen.getByRole('button', { name: '14 days' }))
    fireEvent.click(screen.getByRole('button', { name: 'View dish forecasts' }))
    expect(await screen.findByText(/No forecasts are available/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Back to ingredients' }))
    expect(await screen.findByText('Thursday, Dec 10 – Wednesday, Dec 23')).toBeTruthy()
    expect(
      within(detail()).getByRole('heading', { name: 'Feta over the next 14 days' }),
    ).toBeTruthy()
    expect(fetch.mock.calls.map(([url]) => url)).toContain('/api/forecast/latest')
  })

  it('asks for extra margin only when the forecast did not beat last week in testing', async () => {
    await open()
    expect(screen.queryByRole('region', { name: 'Forecast confidence' })).toBeNull()
    cleanup()
    serve({ ...OVERVIEW, run: OVERVIEW.run && { ...OVERVIEW.run, low_confidence: true } })
    await open()
    const note = within(screen.getByRole('region', { name: 'Forecast confidence' }))
    expect(note.getByText('Plan with extra margin')).toBeTruthy()
  })

  it('warns that amounts may be low when recipes cover under 80% of sales, and names the dishes', async () => {
    serve({ ...OVERVIEW, coverage: LOW_COVERAGE })
    const onNavigate = vi.fn()
    await open({ onNavigate })
    const note = within(screen.getByRole('region', { name: 'Recipe coverage' }))
    expect(note.getByText('Amounts may be low')).toBeTruthy()
    expect(note.getByText(/Recipes cover 72% of your sales from Nov 12 to Dec 9/)).toBeTruthy()
    expect(note.getByText('No recipe yet: Spanakopita (210 sold), Baklava (90 sold)')).toBeTruthy()
    fireEvent.click(note.getByRole('button', { name: 'Add recipes in Menu Mapping' }))
    expect(onNavigate).toHaveBeenCalledWith('menu')
  })

  it('only notes dishes without a recipe when recipes cover most sales', async () => {
    serve({
      ...OVERVIEW,
      coverage: { ...LOW_COVERAGE, mapped_share: '0.9995', low_coverage: false },
    })
    await open()
    const note = within(screen.getByRole('region', { name: 'Recipe coverage' }))
    expect(note.getByText('Some dishes have no recipe yet')).toBeTruthy()
    expect(note.getByText(/Recipes cover 99% of your sales/)).toBeTruthy()
    expect(screen.queryByText('Amounts may be low')).toBeNull()
  })

  it('says nothing about coverage when every dish sold has a recipe', async () => {
    serve({
      ...OVERVIEW,
      coverage: {
        ...LOW_COVERAGE,
        unmapped_plates: '0',
        mapped_share: '1.0000',
        low_coverage: false,
        top_unmapped: [],
      },
    })
    await open()
    expect(screen.queryByRole('region', { name: 'Recipe coverage' })).toBeNull()
  })

  it('sends the kitchen to Menu Mapping when no recipe has usage yet', async () => {
    serve({ ...OVERVIEW, run: null, ingredients: [] })
    const onNavigate = vi.fn()
    render(<Forecast onNavigate={onNavigate} />)
    expect(await screen.findByRole('heading', { name: 'No ingredient usage yet' })).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Go to Menu Mapping' }))
    expect(onNavigate).toHaveBeenCalledWith('menu')
  })

  it('says when usage is ready but no forecast has run', async () => {
    serve({ ...OVERVIEW, run: null })
    render(<Forecast />)
    expect(await screen.findByRole('heading', { name: 'No ingredient forecast yet' })).toBeTruthy()
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('says when the forecast could not be loaded', async () => {
    serve('error')
    render(<Forecast />)
    expect((await screen.findByRole('alert')).textContent).toMatch(
      /Couldn't load the ingredient forecast/,
    )
  })
})
