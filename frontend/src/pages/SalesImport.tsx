// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { ToastConnectLink } from '../components/ToastConnectLink'
import { Alert } from '../components/Alert'
import { Button } from '../components/Button'
import { retrySalesImport, startSalesImport } from '../api/pos'
import { ImportRange } from './sales-import/ImportRange'
import { ImportProgress, ImportSummary } from './sales-import/ImportResult'
import { number } from './sales-import/salesDates'
import { useLatestImport } from './sales-import/useLatestImport'
import './SalesImport.css'
import { LoadingRegion, SkeletonCard } from '../components/Skeleton'

export function SalesImport({ onBack }: { onBack: () => void }) {
  const { job, loading, busy, running, requestError, send } = useLatestImport()

  return (
    <div className="si-page">
      <header className="si-header">
        <div>
          <Button variant="ghost" className="si-back" onClick={onBack}>
            ‹ Back to Settings
          </Button>
          <p className="si-kicker">Toast POS</p>
          <h1>Import sales history</h1>
          <p className="subtitle">
            Bring your Toast orders into POWR so the forecast learns from what you actually sold.
          </p>
        </div>
        <ToastConnectLink className="btn btn-primary">Manage Toast connection</ToastConnectLink>
      </header>

      {requestError && <Alert title="Something went wrong.">{requestError}</Alert>}

      {job?.status === 'failed' && (
        <Alert
          title="The import stopped."
          action={
            <Button size="sm" disabled={busy} onClick={() => send(() => retrySalesImport(job.id))}>
              Retry import
            </Button>
          }
        >
          {job.error} {number.format(job.orders_imported)} orders are already saved; retrying
          continues from there.
        </Alert>
      )}

      {loading && (
        <LoadingRegion label="Loading the latest import…">
          <SkeletonCard lines={2} />
        </LoadingRegion>
      )}

      <ImportRange
        running={running}
        disabled={loading || busy}
        again={job?.status === 'done'}
        onStart={(start, end) => send(() => startSalesImport(start, end))}
      />

      {(job?.status === 'running' || job?.status === 'failed') && <ImportProgress job={job} />}

      {job?.status === 'done' && <ImportSummary job={job} />}
    </div>
  )
}
