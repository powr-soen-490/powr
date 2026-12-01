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
  marketplace_vendor_id: string | null // the marketplace vendor it was copied from
}

export interface ApiVendorItem {
  id: string
  restaurant_id: string
  vendor_id: string
  ingredient_id: string
  pack_description: string
  pack_size_base_unit: string
  price_per_pack: string
  is_preferred: boolean
  marketplace_product_id: string | null // the marketplace product it was copied from
}

export interface VendorUpdate {
  name: string
  contact_email: string | null
  contact_phone: string | null
  delivery_weekdays: number[] // 0 = Monday ... 6 = Sunday; at least one
  order_cutoff_time: string | null // "HH:MM"
  order_minimum_amount: string | null
}

// A vendor copied from the marketplace still needs details only the restaurant knows: its
// order minimum and its order cutoff. Until then it is not ready for orders.
export function needsDetails(vendor: ApiVendor): boolean {
  return (
    vendor.source === 'marketplace' &&
    (vendor.order_minimum_amount === null || vendor.order_cutoff_time === null)
  )
}

async function failure(res: Response, fallback: string): Promise<Error> {
  const body = (await res.json().catch(() => null)) as { detail?: unknown } | null
  return new Error(typeof body?.detail === 'string' ? body.detail : `${fallback} (${res.status})`)
}

export async function updateVendor(id: string, vendor: VendorUpdate): Promise<ApiVendor> {
  const res = await fetch(`/api/vendors/${encodeURIComponent(id)}`, {
    method: 'PUT',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(vendor),
  })
  if (!res.ok) throw await failure(res, 'Could not save the vendor')
  return (await res.json()) as ApiVendor
}

export async function listVendorItems(vendorId: string): Promise<ApiVendorItem[]> {
  const res = await fetch(`/api/vendors/${encodeURIComponent(vendorId)}/items`, {
    credentials: 'include',
  })
  if (!res.ok) throw await failure(res, 'Could not load the vendor items')
  return (await res.json()) as ApiVendorItem[]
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
