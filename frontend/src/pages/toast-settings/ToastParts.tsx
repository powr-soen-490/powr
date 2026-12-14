// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState, type ReactNode } from 'react'
import { motion } from 'motion/react'
import { ArrowRight, ArrowsClockwise, Plug, PlugsConnected } from '@phosphor-icons/react'
import { Skeleton } from '../../components/Skeleton'
import { TransitionLink } from '../../components/TransitionLink'
import type { PosError } from '../../api/pos'
import { SALES_IMPORT_LINK } from '../../layout/navigation'
import { APP_PATH } from '../../lib/routes'
import './ToastParts.css'

function statusText(connected: boolean, needsReconnect: boolean): string {
  if (!connected) return 'Not connected'
  return needsReconnect ? 'Needs reconnect' : 'Connected'
}

function bannerTone(loaded: boolean, connected: boolean, needsReconnect: boolean): string {
  if (!loaded || !connected) return 'off'
  return needsReconnect ? 'warning' : 'ok'
}

// "Connected · Linked to Mykonos Grill" at the top of the page.
export function StatusBanner({
  loading,
  loaded,
  connected,
  needsReconnect,
  place,
  justConnected,
}: {
  loading: boolean
  loaded: boolean
  connected: boolean
  needsReconnect: boolean
  place: string | null
  justConnected: boolean // right after connecting: the plug clicks into place once
}) {
  const tone = bannerTone(loaded, connected, needsReconnect)
  const clicked = justConnected && tone === 'ok'
  return (
    <div className={`toast-banner ${tone}`} role="status">
      <motion.span
        key={clicked ? 'clicked' : 'idle'}
        className="toast-banner-icon"
        aria-hidden="true"
        initial={clicked ? { scale: 0.5, rotate: -30 } : false}
        animate={{ scale: 1, rotate: 0 }}
        transition={{ type: 'spring', stiffness: 520, damping: 14 }}
      >
        {tone === 'ok' ? (
          <PlugsConnected size={24} weight="duotone" />
        ) : (
          <Plug size={24} weight="duotone" />
        )}
      </motion.span>
      <div>
        {loading ? (
          <strong>
            <span className="visually-hidden">Loading…</span>
            <Skeleton width={160} height={18} />
          </strong>
        ) : (
          <strong>{loaded ? statusText(connected, needsReconnect) : 'Unavailable'}</strong>
        )}
        {loaded && connected && (
          <span>
            Linked to <span className="toast-banner-place">{place ?? 'your Toast restaurant'}</span>
          </span>
        )}
      </div>
    </div>
  )
}

// The error from Toast or the server; Retry shows while the connection could not be loaded.
export function ErrorBox({
  error,
  onRetry,
  retrying,
}: {
  error: PosError
  onRetry?: () => void
  retrying: boolean
}) {
  return (
    <div className="toast-error" role="alert">
      <p>{error.message}</p>
      {error.requestId && (
        <p>
          Request ID: <code>{error.requestId}</code>
        </p>
      )}
      {onRetry && (
        <button type="button" onClick={onRetry} disabled={retrying}>
          Retry
        </button>
      )}
    </div>
  )
}

// Client ID and secret, and the Connect or Update button. The Toast page and the setup flow's
// Toast step both use it; the setup flow adds its error above the button (`beforeSubmit`) and
// "Do this later" under it (`children`).
export function CredentialsForm({
  clientId,
  onClientId,
  clientSecret,
  onClientSecret,
  connected,
  busy,
  disabled,
  onSubmit,
  beforeSubmit,
  children,
}: {
  clientId: string
  onClientId: (value: string) => void
  clientSecret: string
  onClientSecret: (value: string) => void
  connected: boolean
  busy: boolean
  disabled: boolean
  onSubmit: () => void
  beforeSubmit?: ReactNode
  children?: ReactNode
}) {
  let label = connected ? 'Update connection' : 'Connect Toast'
  if (busy) label = 'Checking with Toast…'
  return (
    <form
      className="auth-form"
      onSubmit={(event) => {
        event.preventDefault()
        onSubmit()
      }}
    >
      <fieldset className="toast-fields" disabled={disabled}>
        <label className="field" htmlFor="toast-client-id">
          <span className="field-label">Client ID</span>
          <input
            id="toast-client-id"
            className="field-input"
            autoComplete="off"
            value={clientId}
            onChange={(event) => onClientId(event.target.value)}
            required
            pattern=".*\S.*"
          />
        </label>
        <div className="field">
          <label className="field-label" htmlFor="toast-client-secret">
            Client secret
          </label>
          <input
            id="toast-client-secret"
            className="field-input"
            type="password"
            autoComplete="new-password"
            value={clientSecret}
            required
            aria-describedby="toast-secret-help"
            onChange={(event) => onClientSecret(event.target.value)}
          />
          <span className="field-hint" id="toast-secret-help">
            {connected ? 'Paste a new secret to update your connection. ' : ''}
            For your safety, we never show the saved secret again.
          </span>
        </div>
        {beforeSubmit}
        <button className="auth-button toast-save" type="submit">
          {!busy && <ArrowsClockwise size={20} aria-hidden="true" />}
          {label}
        </button>
        {children}
      </fieldset>
    </form>
  )
}

// Disconnect Toast, with a confirmation step first. Once disconnected, the page removes this
// control, which also resets the confirmation; if it fails, the confirmation stays open.
export function DisconnectControl({
  busy,
  disabled,
  onConfirm,
}: {
  busy: boolean
  disabled: boolean
  onConfirm: () => Promise<void>
}) {
  const [confirming, setConfirming] = useState(false)
  if (!confirming) {
    return (
      <div className="toast-disconnect">
        <button
          type="button"
          className="toast-danger"
          disabled={busy || disabled}
          onClick={() => setConfirming(true)}
        >
          Disconnect Toast
        </button>
      </div>
    )
  }
  return (
    <div className="toast-disconnect">
      <div role="group" aria-label="Confirm disconnect">
        <p>Disconnect Toast and remove the saved credentials and connected restaurant?</p>
        <div className="toast-actions">
          <button type="button" disabled={busy} onClick={() => setConfirming(false)}>
            Cancel
          </button>
          <button
            type="button"
            className="toast-danger"
            disabled={busy}
            onClick={() => void onConfirm()}
          >
            {busy ? 'Disconnecting…' : 'Confirm disconnect'}
          </button>
        </div>
      </div>
    </div>
  )
}

// The next onboarding step once Toast is connected.
export function ImportNextStep() {
  return (
    <TransitionLink className="toast-next" to={APP_PATH} state={SALES_IMPORT_LINK}>
      <span className="toast-next-icon" aria-hidden="true">
        <ArrowsClockwise size={22} />
      </span>
      <span>
        <strong>Next: import your sales history</strong>
        <span>POWR reads past orders to learn what your kitchen uses</span>
      </span>
      <ArrowRight size={20} aria-hidden="true" />
    </TransitionLink>
  )
}
