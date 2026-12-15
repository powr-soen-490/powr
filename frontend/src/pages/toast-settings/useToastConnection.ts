// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useRef, useState } from 'react'
import {
  connectToast,
  disconnectToast,
  getToastConnection,
  getToastCredentials,
  PosError,
  type PosCredentials,
  type ToastConnection,
} from '../../api/pos'

// The saved Toast login is shared by the whole app, so it may belong to another restaurant.
// Only show its client ID when this restaurant is connected with it.
function ownClientId(
  credentials: PosCredentials | null,
  restaurant: ToastConnection | null,
): string {
  return restaurant ? (credentials?.client_id ?? '') : ''
}

function asPosError(error: unknown): PosError {
  return error instanceof PosError ? error : new PosError('Something went wrong. Try again.')
}

// The restaurant's Toast connection: loads it for an owner, and connects, updates or removes it.
export function useToastConnection(owner: boolean) {
  const [saved, setSaved] = useState<PosCredentials | null>(null)
  // True right after a successful connect, so the plug icon clicks into place once.
  const [justConnected, setJustConnected] = useState(false)
  const [connection, setConnection] = useState<ToastConnection | null>(null)
  const [clientId, setClientId] = useState('')
  const [clientSecret, setClientSecret] = useState('')
  const [loading, setLoading] = useState(owner)
  const [loaded, setLoaded] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<PosError | null>(null)
  const [notice, setNotice] = useState('')
  const working = useRef(false)

  function show(credentials: PosCredentials | null, restaurant: ToastConnection | null) {
    setSaved(credentials)
    setConnection(restaurant)
    setClientId(ownClientId(credentials, restaurant))
    setLoaded(true)
  }

  useEffect(() => {
    if (!owner) return
    let active = true
    Promise.all([getToastCredentials(), getToastConnection()])
      .then(([credentials, restaurant]) => {
        if (active) show(credentials, restaurant)
      })
      .catch((failure: unknown) => {
        if (active) setError(asPosError(failure))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [owner])

  async function reload() {
    setLoading(true)
    setError(null)
    try {
      const [credentials, restaurant] = await Promise.all([
        getToastCredentials(),
        getToastConnection(),
      ])
      show(credentials, restaurant)
    } catch (failure) {
      setError(asPosError(failure))
    } finally {
      setLoading(false)
    }
  }

  // Runs one change at a time: clears the old messages and the typed secret first.
  async function run(action: () => Promise<void>) {
    working.current = true
    setBusy(true)
    setError(null)
    setNotice('')
    setClientSecret('')
    try {
      await action()
    } catch (failure) {
      setError(asPosError(failure))
    } finally {
      working.current = false
      setBusy(false)
    }
  }

  async function connect() {
    if (!owner || !loaded || working.current) return
    const secret = clientSecret
    await run(async () => {
      // Toast checks the credentials and POWR finds the restaurant GUID from them.
      const restaurant = await connectToast(clientId.trim(), secret)
      setNotice(
        `Connected to ${restaurant.location_name ?? 'your Toast restaurant'}. ` +
          'The saved secret cannot be viewed again.',
      )
      // The connect API does not return the credential metadata, so read it separately.
      setLoaded(false)
      await reload()
      setJustConnected(true)
    })
  }

  async function disconnect() {
    if (!owner || working.current) return
    setJustConnected(false)
    await run(async () => {
      await disconnectToast()
      setSaved(null)
      setConnection(null)
      setClientId('')
      setNotice(
        'Toast disconnected. Saved credentials and the connected restaurant have been removed.',
      )
    })
  }

  const connected = saved !== null && connection !== null
  // Only Toast rejecting the saved client ID or secret needs the owner. An access token that
  // expires on its own is renewed by the server, so it never shows here.
  const needsReconnect = connected && saved.needs_reconnect

  return {
    connection,
    connected,
    needsReconnect,
    clientId,
    setClientId,
    clientSecret,
    setClientSecret,
    loading,
    loaded,
    busy,
    error,
    notice,
    reload,
    connect,
    disconnect,
    justConnected,
  }
}
