// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { Forecast } from './Forecast'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

it('renders the API range, holiday markers and low-confidence flag for each dish', async () => {
  const forecasts = Array.from({ length: 14 }, (_, index) => ({
    item_id: 'gyro', item_name: 'Gyro', business_date: `2026-11-${String(20 + index).padStart(2, '0')}`,
    p10: '2', p50: '4', p90: '8', holiday: index === 6 ? 'thanksgiving' : null,
    low_confidence: true,
  }))
  // Use real consecutive ISO dates over the month boundary.
  forecasts.forEach((point, index) => {
    point.business_date = new Date(Date.UTC(2026, 10, 20 + index)).toISOString().slice(0, 10)
  })
  forecasts.push({
    item_id: 'pita', item_name: 'Pita', business_date: '2026-11-20',
    p10: '1', p50: '3', p90: '5', holiday: null, low_confidence: false,
  })
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({
    run_id: 'run', finished_at: '2026-11-20T00:00:00Z', training_end: '2026-11-19', forecasts,
  })))
  render(<Forecast />)

  expect(await screen.findByRole('img', { name: '14-day forecast for Gyro' })).toBeTruthy()
  const band = screen.getByTestId('forecast-band').getAttribute('points')?.split(' ')
  expect(band).toHaveLength(28)
  expect(band?.[0]).toBe('24,24')
  expect(band?.[27]).toBe('24,153')
  expect(screen.getAllByTestId('holiday-marker')).toHaveLength(1)
  expect(screen.getByRole('status').textContent).toContain('Low confidence')
  const table = screen.getByRole('table')
  expect(within(table).getAllByRole('row')).toHaveLength(15)
  const holidayRow = within(table).getByText('thanksgiving').closest('tr')
  expect(holidayRow?.textContent).toContain('Nov 26')
  expect(holidayRow?.textContent).toContain('8')

  fireEvent.change(screen.getByLabelText('Dish'), { target: { value: 'pita' } })
  expect(screen.getByRole('img', { name: '14-day forecast for Pita' })).toBeTruthy()
  expect(screen.queryByRole('status')).toBeNull()
  expect(screen.queryByTestId('holiday-marker')).toBeNull()
})

it('distinguishes no forecasts from a server error', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(null)))
  const { unmount } = render(<Forecast />)
  expect(await screen.findByText(/No forecasts are available/)).toBeTruthy()
  unmount()

  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 500 })))
  render(<Forecast />)
  expect(await screen.findByRole('alert')).toBeTruthy()
  expect(screen.queryByText(/No forecasts are available/)).toBeNull()
})
