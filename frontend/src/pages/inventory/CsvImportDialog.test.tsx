// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Vendor } from '../../mocks/types'
import { CsvImportDialog } from './CsvImportDialog'

const VENDOR: Vendor = {
  id: '11111111-1111-1111-1111-111111111111',
  name: 'FreshCo',
  phone: '305-555-0100',
  email: 'orders@freshco.test',
  location: 'Miami, FL',
  orderByDay: 'Monday',
  notes: '',
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('CsvImportDialog', () => {
  it('uploads CSV and renders row-by-row rejection report', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({
          imported_count: 1,
          rejected_rows: [
            { row_number: 3, reason: 'pack_size_base_unit must be > 0', raw_data: {} },
          ],
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )
    const onImported = vi.fn()

    render(<CsvImportDialog vendor={VENDOR} onClose={vi.fn()} onImported={onImported} />)

    const input = screen.getByLabelText('Vendor items CSV file')
    const file = new File(['vendor_name,ingredient_id\nFreshCo,123\n'], 'items.csv', {
      type: 'text/csv',
    })
    fireEvent.change(input, { target: { files: [file] } })
    fireEvent.click(screen.getByRole('button', { name: 'Upload CSV' }))

    await waitFor(() => {
      expect(screen.getByText(/Imported 1 row\. 1 rejected\./)).toBeTruthy()
    })
    expect(screen.getByText('pack_size_base_unit must be > 0')).toBeTruthy()
    expect(onImported).toHaveBeenCalledWith(1)
    expect(fetchMock).toHaveBeenCalledOnce()
  })

  it('shows error alert when API returns an error', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ detail: 'CSV missing required columns' }), {
        status: 422,
        headers: { 'Content-Type': 'application/json' },
      }),
    )

    render(<CsvImportDialog vendor={VENDOR} onClose={vi.fn()} onImported={vi.fn()} />)

    const input = screen.getByLabelText('Vendor items CSV file')
    const file = new File(['bad\n'], 'bad.csv', { type: 'text/csv' })
    fireEvent.change(input, { target: { files: [file] } })
    fireEvent.click(screen.getByRole('button', { name: 'Upload CSV' }))

    await waitFor(() => {
      expect(screen.getByText('CSV missing required columns')).toBeTruthy()
    })
  })
})
