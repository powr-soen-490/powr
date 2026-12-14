// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { ToastConnectLink } from '../../components/ToastConnectLink'
import { describeImport, usePosStatus } from '../../layout/usePosStatus'

// "Toast POS · synced 2 h ago" next to the greeting, so the owner sees at a glance whether the
// sales data is fresh. "Sync now" opens Import sales history, where a sync is started.
export function SyncPill({ onSync }: { onSync?: () => void }) {
  const status = usePosStatus()
  if (!status) return null

  if (status.kind === 'not-connected') {
    return (
      <div className="home-sync off">
        <span className="pos-dot" aria-hidden="true" />
        <span>Toast POS · not connected</span>
        <ToastConnectLink className="home-sync-action">Connect</ToastConnectLink>
      </div>
    )
  }

  const { tone, detail } = describeImport(status.latest)
  return (
    <div className={`home-sync ${tone}`}>
      <span className="pos-dot" aria-hidden="true" />
      <span>Toast POS · {detail.charAt(0).toLowerCase() + detail.slice(1)}</span>
      {onSync && (
        <button type="button" className="home-sync-action" onClick={onSync}>
          Sync now
        </button>
      )}
    </div>
  )
}
