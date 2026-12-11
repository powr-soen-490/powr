// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import { getLatestSalesImport, getToastConnection, type SalesImportJob } from '../api/pos'
import { timeAgo } from '../lib/timeAgo'

// Refresh fast while an import runs so its progress moves, and once a minute otherwise so
// "Synced 2 h ago" stays true and a new import shows up without a page refresh.
const RUNNING_POLL_MS = 3_000
const IDLE_POLL_MS = 60_000

export type PosState =
  | { kind: 'not-connected' }
  | { kind: 'connected'; location: string | null; latest: SalesImportJob | null }

// Whether the sales data is flowing: every forecast depends on it. null while loading and when
// the user can't read the POS settings (e.g. a kitchen manager), so callers show nothing.
export function usePosStatus(): PosState | null {
  const [status, setStatus] = useState<PosState | null>(null)

  useEffect(() => {
    let cancelled = false
    let timer: ReturnType<typeof setTimeout> | undefined

    // Both requests only read our database (never Toast), so polling them is safe.
    async function load() {
      clearTimeout(timer)
      let next: PosState | null = null
      try {
        const connection = await getToastConnection()
        next = connection
          ? {
              kind: 'connected',
              location: connection.location_name,
              latest: await getLatestSalesImport(),
            }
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

  return status
}

// The colour and the short line describing the latest import of a connected POS.
export function describeImport(latest: SalesImportJob | null): {
  tone: 'ok' | 'warning'
  detail: string
} {
  if (latest?.status === 'running')
    return { tone: 'ok', detail: `Importing sales… ${latest.percent}%` }
  if (latest?.status === 'failed') return { tone: 'warning', detail: 'Last import failed' }
  if (latest?.finished_at)
    return { tone: 'ok', detail: `Synced ${timeAgo(new Date(latest.finished_at))}` }
  return { tone: 'ok', detail: 'No sales imported yet' }
}
