// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { importVendorItemsCsv, type CsvImportResponse } from '../../api/vendors'
import { Alert } from '../../components/Alert'
import { Button } from '../../components/Button'
import { Dialog } from '../../components/Dialog'
import type { Vendor } from '../../mocks/types'

export function CsvImportDialog({
  vendor,
  onClose,
  onImported,
}: {
  vendor: Vendor
  onClose: () => void
  onImported: (importedCount: number) => void
}) {
  const [file, setFile] = useState<File | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [report, setReport] = useState<CsvImportResponse | null>(null)

  async function handleImport() {
    if (!file) return
    setSubmitting(true)
    setError(null)
    try {
      const result = await importVendorItemsCsv(vendor.id, file)
      setReport(result)
      if (result.imported_count > 0) onImported(result.imported_count)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to import CSV')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Dialog
      open
      width={600}
      title={`Import items for ${vendor.name}`}
      onClose={onClose}
      actions={
        <>
          <Button onClick={onClose}>Close</Button>
          <Button variant="primary" disabled={!file || submitting} onClick={handleImport}>
            {submitting ? 'Importing…' : 'Upload CSV'}
          </Button>
        </>
      }
    >
      <p className="caption">
        Required columns: <code>vendor_name</code>, <code>ingredient_id</code>,{' '}
        <code>pack_description</code>, <code>pack_size_base_unit</code>,{' '}
        <code>price_per_pack</code> (optional: <code>is_preferred</code>).
      </p>
      <input
        type="file"
        accept=".csv,text/csv"
        aria-label="Vendor items CSV file"
        onChange={(e) => {
          setFile(e.target.files?.[0] ?? null)
          setReport(null)
          setError(null)
        }}
      />
      {error && <Alert title="Import error">{error}</Alert>}
      {report && (
        <div className="csv-report">
          <p className="strong">
            Imported {report.imported_count} row{report.imported_count === 1 ? '' : 's'}.{' '}
            {report.rejected_rows.length} rejected.
          </p>
          {report.rejected_rows.length > 0 && (
            <table className="items-table">
              <thead>
                <tr>
                  <th>Row</th>
                  <th>Reason</th>
                </tr>
              </thead>
              <tbody>
                {report.rejected_rows.map((r) => (
                  <tr key={r.row_number}>
                    <td className="num">{r.row_number}</td>
                    <td>{r.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </Dialog>
  )
}
