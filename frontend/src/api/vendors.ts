// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

export interface ApiVendor {
  id: string
  restaurant_id: string
  name: string
  contact_email: string | null
  contact_phone: string | null
  delivery_weekdays: number[]
  order_cutoff_time: string | null
  order_minimum_amount: string | null
  source: 'manual' | 'marketplace'
}

export interface RejectedCsvRow {
  row_number: number
  reason: string
  raw_data: Record<string, string>
}

export interface CsvImportResponse {
  imported_count: number
  rejected_rows: RejectedCsvRow[]
}

export async function listVendors(): Promise<ApiVendor[]> {
  const res = await fetch('/api/vendors', { credentials: 'include' })
  if (!res.ok) {
    throw new Error(`Failed to load vendors (${res.status})`)
  }
  return (await res.json()) as ApiVendor[]
}

export interface NewVendor {
  name: string
  delivery_weekdays: number[] // 0 = Monday ... 6 = Sunday; at least one
}

export async function createVendor(vendor: NewVendor): Promise<ApiVendor> {
  const res = await fetch('/api/vendors', {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(vendor),
  })
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as { detail?: unknown } | null
    const detail = typeof body?.detail === 'string' ? body.detail : null
    throw new Error(detail ?? `Could not create the vendor (${res.status})`)
  }
  return (await res.json()) as ApiVendor
}

export async function importVendorItemsCsv(
  vendorId: string,
  file: File,
): Promise<CsvImportResponse> {
  const csv_content = await file.text()

  const res = await fetch(`/api/vendors/${encodeURIComponent(vendorId)}/items/import-csv`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ csv_content }),
  })
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as { detail?: string } | null
    throw new Error(body?.detail ?? `Import failed (${res.status})`)
  }
  return (await res.json()) as CsvImportResponse
}
