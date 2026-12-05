// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { ToastConnectLink } from '../components/ToastConnectLink'
import { useEffect, useState } from 'react'
import { CalendarBlank, CheckCircle, ForkKnife, Receipt } from '@phosphor-icons/react'
import { Alert } from '../components/Alert'
import { Button } from '../components/Button'
import { DateField } from '../components/fields'
import { SyncStatus } from '../components/SyncStatus'
import {
  PosError,
  getLatestSalesImport,
  retrySalesImport,
  startSalesImport,
  type SalesImportJob,
} from '../api/pos'
import './SalesImport.css'
import { LoadingRegion, SkeletonCard } from '../components/Skeleton'

// Mykonos Grill's Toast history starts in 2024 (story #52); the server uses the same default.
const HISTORY_START = '2024-01-01'
// How often the page asks for progress while an import runs. Each poll also keeps the
// free-tier server awake, which is why the page asks the owner to keep it open.
const POLL_MS = 2000
// A business day ends after closing, often around 4am the next morning, so the newest day
// that can be imported is the one that ended 36 hours after midnight UTC (as on the server).
const BUSINESS_DAY_SETTLE_MS = 36 * 60 * 60 * 1000

const number = new Intl.NumberFormat('en-US')

function lastFinishedBusinessDay(now: number = Date.now()): string {
  return new Date(now - BUSINESS_DAY_SETTLE_MS).toISOString().slice(0, 10)
}

function formatDate(iso: string): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

// "Last 30 days" ends on the newest finished business day and counts it as one of the 30.
function daysBefore(iso: string, days: number): string {
  const date = new Date(`${iso}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() - (days - 1))
  return date.toISOString().slice(0, 10)
}

function presetsFor(latestDay: string) {
  return [
    { label: 'Last 7 days', start: daysBefore(latestDay, 7) },
    { label: 'Last 30 days', start: daysBefore(latestDay, 30) },
    { label: 'Last 90 days', start: daysBefore(latestDay, 90) },
    { label: 'All history', start: HISTORY_START },
  ]
}

function errorMessage(error: unknown): string {
  return error instanceof PosError ? error.message : 'Something went wrong. Try again.'
}

export function SalesImport({ onBack }: { onBack: () => void }) {
  const latestDay = lastFinishedBusinessDay()
  const [start, setStart] = useState(HISTORY_START)
  const [end, setEnd] = useState(latestDay)
  const [job, setJob] = useState<SalesImportJob | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [requestError, setRequestError] = useState<string | null>(null)

  const running = job?.status === 'running'
  const rangeError = start && end && start > end ? 'Start date must be before the end date.' : undefined

  // Load the latest import when the page opens, and keep polling while it runs.
  useEffect(() => {
    if (!loading && !running) return
    let cancelled = false
    const timer = setTimeout(async () => {
      try {
        const latest = await getLatestSalesImport()
        if (!cancelled) {
          setJob(latest)
          setRequestError(null)
        }
      } catch (error) {
        if (!cancelled) setRequestError(errorMessage(error))
      } finally {
        if (!cancelled) setLoading(false)
      }
    }, loading ? 0 : POLL_MS)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [loading, running, job])

  async function send(action: () => Promise<SalesImportJob>) {
    setBusy(true)
    setRequestError(null)
    try {
      setJob(await action())
    } catch (error) {
      setRequestError(errorMessage(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="si-page">
      <header className="si-header">
        <div>
          <Button variant="ghost" className="si-back" onClick={onBack}>‹ Back to Settings</Button>
          <p className="si-kicker">Toast POS</p>
          <h1>Import sales history</h1>
          <p className="subtitle">Bring your Toast orders into POWR so the forecast learns from what you actually sold.</p>
        </div>
        <ToastConnectLink className="btn btn-primary">Manage Toast connection</ToastConnectLink>
      </header>

      {requestError && <Alert title="Something went wrong.">{requestError}</Alert>}

      {job?.status === 'failed' && (
        <Alert
          title="The import stopped."
          action={<Button size="sm" disabled={busy} onClick={() => send(() => retrySalesImport(job.id))}>Retry import</Button>}
        >
          {job.error} {number.format(job.orders_imported)} orders are already saved; retrying continues from there.
        </Alert>
      )}

      {loading && (
        <LoadingRegion label="Loading the latest import…">
          <SkeletonCard lines={2} />
        </LoadingRegion>
      )}

      <section className="card si-card import-card" aria-label="Import range">
        <h2>Which days to import</h2>
        <p className="label">The more history POWR has, the better it learns your busy days. Defaults to everything available in Toast.</p>
        <div className="si-presets" role="group" aria-label="Quick ranges">
          {presetsFor(latestDay).map((preset) => {
            const on = start === preset.start && end === latestDay
            return (
              <button
                key={preset.label}
                type="button"
                className={on ? 'on' : undefined}
                aria-pressed={on}
                disabled={running}
                onClick={() => { setStart(preset.start); setEnd(latestDay) }}
              >
                {preset.label}
              </button>
            )
          })}
        </div>
        <div className="field-row import-range">
          <DateField label="From" value={start} onChange={setStart} min={HISTORY_START} max={latestDay}
            disabled={running} error={rangeError} />
          <DateField label="To" value={end} onChange={setEnd} min={HISTORY_START} max={latestDay}
            disabled={running} />
          <Button variant="primary" onClick={() => send(() => startSalesImport(start, end))}
            disabled={loading || busy || running || !start || !end || Boolean(rangeError)}>
            {job?.status === 'done' ? 'Import again' : 'Start import'}
          </Button>
        </div>
      </section>

      {(job?.status === 'running' || job?.status === 'failed') && (
        <section className="card si-card si-progress" aria-label="Import progress">
          <div className="si-progress-head">
            <h2>Importing orders</h2>
            <span className="si-percent">{job.percent}%</span>
          </div>
          <SyncStatus
            text={`${number.format(job.orders_imported)} orders imported · ${job.percent}% done`}
            progress={job.percent}
          />
          {running && (
            <p className="label">
              Day {number.format(job.days_completed)} of {number.format(job.total_days)}.
              Keep this page open until the import finishes.
            </p>
          )}
        </section>
      )}

      {job?.status === 'done' && (
        <section className="si-done" aria-label="Import summary">
          <p className="si-complete">
            <CheckCircle size={22} weight="fill" aria-hidden="true" />
            Import complete · {formatDate(job.start_date)} – {formatDate(job.end_date)}
          </p>
          <div className="si-stats">
            <div className="card si-stat">
              <span className="si-stat-icon" aria-hidden="true"><Receipt size={22} weight="duotone" /></span>
              <span className="label">Orders imported</span>
              <strong>{number.format(job.orders_imported)}</strong>
            </div>
            <div className="card si-stat">
              <span className="si-stat-icon" aria-hidden="true"><ForkKnife size={22} weight="duotone" /></span>
              <span className="label">Items imported</span>
              <strong>{number.format(job.items_imported)}</strong>
            </div>
            <div className="card si-stat">
              <span className="si-stat-icon" aria-hidden="true"><CalendarBlank size={22} weight="duotone" /></span>
              <span className="label">Date span</span>
              <strong>{number.format(job.total_days)} days</strong>
              <span className="label">{formatDate(job.start_date)} – {formatDate(job.end_date)}</span>
            </div>
          </div>
        </section>
      )}
    </div>
  )
}
