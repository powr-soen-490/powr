// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import { getLatestSalesImport, getToastConnection, type SalesImportJob } from '../api/pos'
import { timeAgo } from '../lib/timeAgo'

// Refresh fast while an import runs so its progress moves, and once a minute otherwise so
// "Synced 2 h ago" stays true and a new import shows up without a page refresh.
const RUNNING_POLL_MS = 3_000
const IDLE_POLL_MS = 60_000

type Status =
  | { kind: 'not-connected' }
  | { kind: 'connected'; latest: SalesImportJob | null }

// Whether the sales data is flowing, at the bottom of the sidebar: every forecast depends on it.
// Hidden while loading and when the user can't read the POS settings (e.g. a kitchen manager).
export function PosStatus() {
  const [status, setStatus] = useState<Status | null>(null)

  useEffect(() => {
    let cancelled = false
    let timer: ReturnType<typeof setTimeout> | undefined

    // Both requests only read our database (never Toast), so polling them is safe.
    async function load() {
      clearTimeout(timer)
      let next: Status | null = null
      try {
        const connection = await getToastConnection()
        next = connection
          ? { kind: 'connected', latest: await getLatestSalesImport() }
          : { kind: 'not-connected' }
        if (!cancelled) setStatus(next)
      } catch {
        // Not allowed or offline: keep what is shown rather than guess.
      }
      if (cancelled) return
      const running = next?.kind === 'connected' && next.latest?.status === 'running'
      timer = setTimeout(() => void load(), running ? RUNNING_POLL_MS : IDLE_POLL_MS)
    }

    const onFocus = () => void load()
    void load()
    window.addEventListener('focus', onFocus)
    return () => {
      cancelled = true
      clearTimeout(timer)
      window.removeEventListener('focus', onFocus)
    }
  }, [])

  if (!status) return null

  if (status.kind === 'not-connected') {
    return (
      <output className="pos-status off">
        <span className="pos-dot" aria-hidden="true" />
        <div>
          <strong>Toast POS not connected</strong>
          <a href="/settings/pos">Connect Toast</a>
        </div>
      </output>
    )
  }

  const { latest } = status
  let tone = 'ok'
  let detail = 'No sales imported yet'
  if (latest?.status === 'running') {
    detail = `Importing sales… ${latest.percent}%`
  } else if (latest?.status === 'failed') {
    tone = 'warning'
    detail = 'Last import failed'
  } else if (latest?.finished_at) {
    detail = `Synced ${timeAgo(new Date(latest.finished_at))}`
  }

  return (
    <output className={`pos-status ${tone}`}>
      <span className="pos-dot" aria-hidden="true" />
      <div>
        <strong>Toast POS connected</strong>
        <span>{detail}</span>
      </div>
    </output>
  )
}
