// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useRef, useState, type SubmitEvent } from 'react'
import { TransitionLink } from '../components/TransitionLink'
import type { AuthUser } from '../api/auth'
import {
  connectToast, disconnectToast, getToastConnection, getToastCredentials, PosError,
  type PosCredentials, type ToastConnection,
} from '../api/pos'
import { motion } from 'motion/react'
import { ArrowRight, ArrowsClockwise, Plug, PlugsConnected } from '@phosphor-icons/react'
import AuthLayout from '../components/auth/AuthLayout'
import { SetupSteps } from '../components/auth/SetupSteps'
import { SALES_IMPORT_LINK, SETTINGS_LINK } from '../layout/navigation'
import './ToastSettings.css'
import { Skeleton } from '../components/Skeleton'

export function ToastSettings({ user }: { user: AuthUser }) {
  const owner = user.role === 'owner'
  const [saved, setSaved] = useState<PosCredentials | null>(null)
  const [connection, setConnection] = useState<ToastConnection | null>(null)
  const [clientId, setClientId] = useState('')
  const [clientSecret, setClientSecret] = useState('')
  const [loading, setLoading] = useState(owner)
  const [loaded, setLoaded] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<PosError | null>(null)
  const [notice, setNotice] = useState('')
  const [confirmDisconnect, setConfirmDisconnect] = useState(false)
  // True right after a successful connect, so the plug icon clicks into place once.
  const [justConnected, setJustConnected] = useState(false)
  const working = useRef(false)

  useEffect(() => {
    if (!owner) return
    let active = true
    Promise.all([getToastCredentials(), getToastConnection()]).then(([credentials, restaurant]) => {
      if (!active) return
      setSaved(credentials)
      setConnection(restaurant)
      setClientId(ownClientId(credentials, restaurant))
      setLoaded(true)
    }).catch((failure: unknown) => {
      if (active) setError(asPosError(failure))
    }).finally(() => {
      if (active) setLoading(false)
    })
    return () => { active = false }
  }, [owner])

  async function reload() {
    setLoading(true)
    setError(null)
    try {
      const [credentials, restaurant] = await Promise.all([getToastCredentials(), getToastConnection()])
      setSaved(credentials)
      setConnection(restaurant)
      setClientId(ownClientId(credentials, restaurant))
      setLoaded(true)
    } catch (failure) {
      setError(asPosError(failure))
    } finally {
      setLoading(false)
    }
  }

  async function save(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!owner || !loaded || working.current) return
    working.current = true
    setBusy(true)
    setError(null)
    setNotice('')
    const secret = clientSecret
    setClientSecret('')
    try {
      // Toast checks the credentials and POWR finds the restaurant GUID from them.
      const restaurant = await connectToast(clientId.trim(), secret)
      setNotice(`Connected to ${restaurant.location_name ?? 'your Toast restaurant'}. `
        + 'The saved secret cannot be viewed again.')
      // The connect API does not return the credential metadata, so read it separately.
      setLoaded(false)
      await reload()
      setJustConnected(true)
    } catch (failure) {
      setError(asPosError(failure))
    } finally {
      working.current = false
      setBusy(false)
    }
  }

  async function disconnect() {
    if (!owner || working.current) return
    working.current = true
    setBusy(true)
    setError(null)
    setNotice('')
    setClientSecret('')
    setJustConnected(false)
    try {
      await disconnectToast()
      setSaved(null)
      setConnection(null)
      setClientId('')
      setConfirmDisconnect(false)
      setNotice('Toast disconnected. Saved credentials and the connected restaurant have been removed.')
    } catch (failure) {
      setError(asPosError(failure))
    } finally {
      working.current = false
      setBusy(false)
    }
  }

  const connected = saved !== null && connection !== null
  // Only Toast rejecting the saved client ID or secret needs the owner. An access token that
  // expires on its own is renewed by the server, so it never shows here.
  const needsReconnect = connected && saved.needs_reconnect
  const status = connected ? (needsReconnect ? 'Needs reconnect' : 'Connected') : 'Not connected'
  const tone = loaded && connected ? (needsReconnect ? 'warning' : 'ok') : 'off'

  return (
    <AuthLayout title="Toast connection"
      subtitle="Paste your Toast API keys. POWR finds your restaurant and imports your sales."
      aside={<SetupSteps current={2} />}
      logoHref="/"
      error={null} footer={null}
      backLink={<TransitionLink className="btn btn-ghost" to="/" state={SETTINGS_LINK}>
        ‹ Back to Settings
      </TransitionLink>}>
      {!owner ? <p>Only restaurant owners can view or change POS credentials.</p> : <>
        <div className={`toast-banner ${tone}`} role="status">
          <motion.span
            key={justConnected && tone === 'ok' ? 'clicked' : 'idle'}
            className="toast-banner-icon"
            aria-hidden="true"
            initial={justConnected && tone === 'ok' ? { scale: 0.5, rotate: -30 } : false}
            animate={{ scale: 1, rotate: 0 }}
            transition={{ type: 'spring', stiffness: 520, damping: 14 }}
          >
            {tone === 'ok' ? <PlugsConnected size={24} weight="duotone" /> : <Plug size={24} weight="duotone" />}
          </motion.span>
          <div>
            {loading
              ? <strong><span className="visually-hidden">Loading…</span><Skeleton width={160} height={18} /></strong>
              : <strong>{loaded ? status : 'Unavailable'}</strong>}
            {loaded && connected && <span>
              Linked to <span className="toast-banner-place">{connection.location_name ?? 'your Toast restaurant'}</span>
            </span>}
          </div>
        </div>
        {loaded && needsReconnect && <p className="toast-error" role="alert">
          Toast rejected the saved client ID or secret. Enter working ones below to reconnect.
        </p>}
        {error && <div className="toast-error" role="alert">
          <p>{error.message}</p>
          {error.requestId && <p>Request ID: <code>{error.requestId}</code></p>}
          {!loaded && <button type="button" onClick={reload} disabled={loading}>Retry</button>}
        </div>}
        {notice && <p className="toast-notice" role="status">{notice}</p>}
        <form className="auth-form" onSubmit={save}>
          <fieldset className="toast-fields" disabled={loading || busy || !loaded}>
            <label className="field" htmlFor="toast-client-id">
              <span className="field-label">Client ID</span>
              <input id="toast-client-id" className="field-input" autoComplete="off"
                value={clientId} onChange={(event) => setClientId(event.target.value)}
                required pattern=".*\S.*" />
            </label>
            <div className="field">
              <label className="field-label" htmlFor="toast-client-secret">Client secret</label>
              <input id="toast-client-secret" className="field-input" type="password"
                autoComplete="new-password" value={clientSecret} required
                aria-describedby="toast-secret-help"
                onChange={(event) => setClientSecret(event.target.value)} />
              <span className="field-hint" id="toast-secret-help">
                {connected ? 'Paste a new secret to update your connection. ' : ''}
                For your safety, we never show the saved secret again.
              </span>
            </div>
            <button className="auth-button toast-save" type="submit">
              {!busy && <ArrowsClockwise size={20} aria-hidden="true" />}
              {busy ? 'Checking with Toast…' : connected ? 'Update connection' : 'Connect Toast'}
            </button>
          </fieldset>
        </form>
        {connection && <div className="toast-disconnect">
          {confirmDisconnect ? <div role="group" aria-label="Confirm disconnect">
            <p>Disconnect Toast and remove the saved credentials and connected restaurant?</p>
            <div className="toast-actions">
              <button type="button" disabled={busy} onClick={() => setConfirmDisconnect(false)}>Cancel</button>
              <button type="button" className="toast-danger" disabled={busy} onClick={disconnect}>
                {busy ? 'Disconnecting…' : 'Confirm disconnect'}
              </button>
            </div>
          </div> : <button type="button" className="toast-danger" disabled={busy || loading || !loaded}
            onClick={() => setConfirmDisconnect(true)}>Disconnect Toast</button>}
        </div>}
        {loaded && connected && !needsReconnect && (
          <TransitionLink className="toast-next" to="/" state={SALES_IMPORT_LINK}>
            <span className="toast-next-icon" aria-hidden="true"><ArrowsClockwise size={22} /></span>
            <span>
              <strong>Next: import your sales history</strong>
              <span>POWR reads past orders to learn what your kitchen uses</span>
            </span>
            <ArrowRight size={20} aria-hidden="true" />
          </TransitionLink>
        )}
      </>}
    </AuthLayout>
  )
}

// The saved Toast login is shared by the whole app, so it may belong to another restaurant.
// Only show its client ID when this restaurant is connected with it.
function ownClientId(credentials: PosCredentials | null, restaurant: ToastConnection | null): string {
  return restaurant ? credentials?.client_id ?? '' : ''
}

function asPosError(error: unknown): PosError {
  return error instanceof PosError ? error : new PosError('Something went wrong. Try again.')
}
