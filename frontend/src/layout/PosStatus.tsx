// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { ToastConnectLink } from '../components/ToastConnectLink'
import { describeImport, usePosStatus } from './usePosStatus'

// Whether the sales data is flowing, at the bottom of the sidebar: every forecast depends on it.
// Hidden while loading and when the user can't read the POS settings (e.g. a kitchen manager).
export function PosStatus() {
  const status = usePosStatus()

  if (!status) return null

  if (status.kind === 'not-connected') {
    return (
      <output className="pos-status off">
        <span className="pos-dot" aria-hidden="true" />
        <div>
          <strong>Toast POS not connected</strong>
          <ToastConnectLink>Connect Toast</ToastConnectLink>
        </div>
      </output>
    )
  }

  const { tone, detail } = describeImport(status.latest)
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
