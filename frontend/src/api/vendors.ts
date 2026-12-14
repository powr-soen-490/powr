// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { readDetail, send } from './client'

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

// Every call goes through client.ts, so VITE_API_URL and the network-error message apply here
// too. A failed call throws the server's message, or `fallback (status)` when there is none.
async function request<T>(
  method: string,
  path: string,
  body: unknown,
  fallback: string,
): Promise<T> {
  const res = await send(method, path, body, (message) => new Error(message))
  if (!res.ok) throw new Error((await readDetail(res)) ?? `${fallback} (${res.status})`)
  return (await res.json()) as T
}

export function updateVendor(id: string, vendor: VendorUpdate): Promise<ApiVendor> {
  return request(
    'PUT',
    `/api/vendors/${encodeURIComponent(id)}`,
    vendor,
    'Could not save the vendor',
  )
}

export function listVendorItems(vendorId: string): Promise<ApiVendorItem[]> {
  return request(
    'GET',
    `/api/vendors/${encodeURIComponent(vendorId)}/items`,
    undefined,
    'Could not load the vendor items',
  )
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

export function listVendors(): Promise<ApiVendor[]> {
  return request('GET', '/api/vendors', undefined, 'Failed to load vendors')
}

export interface NewVendor {
  name: string
  delivery_weekdays: number[] // 0 = Monday ... 6 = Sunday; at least one
}

export function createVendor(vendor: NewVendor): Promise<ApiVendor> {
  return request('POST', '/api/vendors', vendor, 'Could not create the vendor')
}

export async function importVendorItemsCsv(
  vendorId: string,
  file: File,
): Promise<CsvImportResponse> {
  const csv_content = await file.text()

  return request(
    'POST',
    `/api/vendors/${encodeURIComponent(vendorId)}/items/import-csv`,
    { csv_content },
    'Import failed',
  )
}
