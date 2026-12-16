// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { DishForecast } from './DishForecast'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

it('renders the API range, holiday markers and low-confidence flag for each dish', async () => {
  const forecasts = Array.from({ length: 14 }, (_, index) => ({
    item_id: 'gyro',
    item_name: 'Gyro',
    business_date: `2026-11-${String(20 + index).padStart(2, '0')}`,
    p10: '2',
    p50: '4',
    p90: '8',
    holiday: index === 6 ? 'thanksgiving' : null,
    low_confidence: true,
  }))
  // Use real consecutive ISO dates over the month boundary.
  forecasts.forEach((point, index) => {
    point.business_date = new Date(Date.UTC(2026, 10, 20 + index)).toISOString().slice(0, 10)
  })
  forecasts.push({
    item_id: 'pita',
    item_name: 'Pita',
    business_date: '2026-11-20',
    p10: '1',
    p50: '3',
    p90: '5',
    holiday: null,
    low_confidence: false,
  })
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(
      Response.json({
        run_id: 'run',
        finished_at: '2026-11-20T00:00:00Z',
        training_end: '2026-11-19',
        forecasts,
      }),
    ),
  )
  render(<DishForecast onBack={() => {}} />)

  expect(await screen.findByRole('img', { name: '14-day forecast for Gyro' })).toBeTruthy()
  const band = screen.getByTestId('forecast-band').getAttribute('points')?.split(' ')
  expect(band).toHaveLength(28)
  expect(band?.[0]).toBe('24,24')
  expect(band?.[27]).toBe('24,204')
  expect(screen.getAllByTestId('holiday-marker')).toHaveLength(1)
  expect(screen.getByRole('status').textContent).toContain('Low confidence')
  const table = screen.getByRole('table', { name: 'Daily forecast' })
  expect(within(table).getAllByRole('row')).toHaveLength(15)
  const holidayRow = within(table).getByText('thanksgiving').closest('tr')
  expect(holidayRow?.textContent).toContain('Nov 26')
  expect(holidayRow?.textContent).toContain('8')

  expect(within(screen.getByRole('region', { name: 'Dish forecast' })).getByText('56')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: '7 days' }))
  expect(screen.getByRole('img', { name: '7-day forecast for Gyro' })).toBeTruthy()
  expect(within(screen.getByRole('region', { name: 'Dish forecast' })).getByText('28')).toBeTruthy()
  expect(within(table).getAllByRole('row')).toHaveLength(8)

  fireEvent.change(screen.getByLabelText('Search dishes'), { target: { value: 'pita' } })
  const allDishes = screen.getByRole('table', { name: 'All dishes' })
  expect(within(allDishes).queryByText('Gyro')).toBeNull()
  const scroll = vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
  fireEvent.click(within(allDishes).getByRole('button', { name: 'Pita' }))
  expect(screen.getByRole('img', { name: '7-day forecast for Pita' })).toBeTruthy()
  expect(scroll).toHaveBeenCalled()
  expect(screen.queryByRole('status')).toBeNull()
  expect(screen.queryByTestId('holiday-marker')).toBeNull()
})

it('distinguishes no forecasts from a server error', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(null)))
  const { unmount } = render(<DishForecast onBack={() => {}} />)
  expect(await screen.findByText(/No forecasts are available/)).toBeTruthy()
  unmount()

  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 500 })))
  render(<DishForecast onBack={() => {}} />)
  expect(await screen.findByRole('alert')).toBeTruthy()
  expect(screen.queryByText(/No forecasts are available/)).toBeNull()
})

it('keeps the selected dish when the period changes its ranking', async () => {
  const forecasts = ['A', 'B'].flatMap((item) =>
    Array.from({ length: 14 }, (_, index) => {
      const value = item === 'A' ? '5' : index < 7 ? '8' : '0'
      return {
        item_id: item,
        item_name: item,
        business_date: new Date(Date.UTC(2026, 10, 20 + index)).toISOString().slice(0, 10),
        p10: value,
        p50: value,
        p90: value,
        holiday: null,
        low_confidence: false,
      }
    }),
  )
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(
      Response.json({
        run_id: 'run',
        finished_at: '2026-11-20T00:00:00Z',
        training_end: '2026-11-19',
        forecasts,
      }),
    ),
  )
  render(<DishForecast onBack={() => {}} />)
  expect(await screen.findByRole('img', { name: '14-day forecast for A' })).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: '7 days' }))
  expect(screen.getByRole('img', { name: '7-day forecast for A' })).toBeTruthy()
})

it('asks for extra margin when the run did not beat last week in testing', async () => {
  const forecasts = Array.from({ length: 14 }, (_, index) => ({
    item_id: 'gyro',
    item_name: 'Gyro',
    business_date: new Date(Date.UTC(2026, 10, 20 + index)).toISOString().slice(0, 10),
    p10: '2',
    p50: '4',
    p90: '8',
    holiday: null,
    low_confidence: false,
  }))
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(
      Response.json({
        run_id: 'run',
        finished_at: '2026-11-20T00:00:00Z',
        training_end: '2026-11-19',
        forecasts,
        low_confidence: true,
      }),
    ),
  )
  render(<DishForecast onBack={() => {}} />)
  const note = await screen.findByRole('region', { name: 'Forecast confidence' })
  expect(within(note).getByText('Plan with extra margin')).toBeTruthy()
})
