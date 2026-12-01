// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

export interface RejectedCsvRow {
  row_number: number
  reason: string
  raw_data: Record<string, string>
}

export interface CsvImportResponse {
  imported_count: number
  rejected_rows: RejectedCsvRow[]
}

export async function importVendorItemsCsv(
  vendorId: string,
  file: File,
): Promise<CsvImportResponse> {
  const form = new FormData()
  form.append('file', file)

  const res = await fetch(`/api/vendors/${encodeURIComponent(vendorId)}/items/import-csv`, {
    method: 'POST',
    credentials: 'include',
    body: form,
  })
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as { detail?: string } | null
    throw new Error(body?.detail ?? `Import failed (${res.status})`)
  }
  return (await res.json()) as CsvImportResponse
}
