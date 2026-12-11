// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import { PosError, getLatestSalesImport, type SalesImportJob } from '../../api/pos'

// How often the page asks for progress while an import runs. Each poll also keeps the
// free-tier server awake, which is why the page asks the owner to keep it open.
const POLL_MS = 2000

function errorMessage(error: unknown): string {
  return error instanceof PosError ? error.message : 'Something went wrong. Try again.'
}

// The latest sales import: loaded when the page opens, polled while it runs. send() starts or
// retries one.
export function useLatestImport() {
  const [job, setJob] = useState<SalesImportJob | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [requestError, setRequestError] = useState<string | null>(null)
  const running = job?.status === 'running'

  useEffect(() => {
    if (!loading && !running) return
    let cancelled = false
    const timer = setTimeout(
      async () => {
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
      },
      loading ? 0 : POLL_MS,
    )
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

  return { job, loading, busy, running, requestError, send }
}
