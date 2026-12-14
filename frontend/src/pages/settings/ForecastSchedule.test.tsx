// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { ForecastSchedule } from './ForecastSchedule'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

it('loads and saves the frequency and start day', async () => {
  const fetch = vi.fn((_url: RequestInfo | URL, init?: RequestInit) =>
    Promise.resolve(
      Response.json(
        init?.method === 'PUT'
          ? JSON.parse(String(init.body))
          : { frequency: 'weekly', start_day: 0 },
      ),
    ),
  )
  vi.stubGlobal('fetch', fetch)
  render(<ForecastSchedule canEdit />)

  const frequency = (await screen.findByLabelText('Frequency')) as HTMLSelectElement
  const day = screen.getByLabelText('Start day') as HTMLSelectElement
  expect(frequency.value).toBe('weekly')
  expect(day.value).toBe('0')
  fireEvent.change(day, { target: { value: '2' } })
  fireEvent.click(screen.getByRole('button', { name: 'Save schedule' }))
  await screen.findByText('Forecast schedule saved.')
  expect(JSON.parse(String(fetch.mock.calls[1][1]?.body))).toEqual({
    frequency: 'weekly',
    start_day: 2,
  })

  fireEvent.change(frequency, { target: { value: 'daily' } })
  expect(day.disabled).toBe(true)
})

it('surfaces loading errors and does not offer edits to managers', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 500 })))
  const { unmount } = render(<ForecastSchedule canEdit />)
  expect(await screen.findByRole('alert')).toBeTruthy()
  unmount()

  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(Response.json({ frequency: 'daily', start_day: 0 })),
  )
  render(<ForecastSchedule canEdit={false} />)
  await waitFor(() =>
    expect((screen.getByLabelText('Frequency') as HTMLSelectElement).disabled).toBe(true),
  )
  expect(screen.queryByRole('button', { name: 'Save schedule' })).toBeNull()
})
