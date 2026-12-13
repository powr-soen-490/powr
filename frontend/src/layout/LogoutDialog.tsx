// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { logout } from '../api/auth'
import { Button } from '../components/Button'
import { Dialog } from '../components/Dialog'

// Asks before logging out. Used by the sidebar and by the phone layout's account sheet.
export function LogoutDialog({
  open,
  onClose,
  onLoggedOut,
}: {
  open: boolean
  onClose: () => void
  onLoggedOut: () => void
}) {
  const [loggingOut, setLoggingOut] = useState(false)
  const [logoutError, setLogoutError] = useState(false)

  function close() {
    onClose()
    setLogoutError(false)
  }

  async function handleLogout() {
    setLoggingOut(true)
    setLogoutError(false)
    try {
      await logout()
      onLoggedOut()
    } catch {
      // Stay signed in when the server cannot be reached. The session is still valid.
      setLogoutError(true)
    } finally {
      setLoggingOut(false)
    }
  }

  return (
    <Dialog
      open={open}
      title="Log out of POWR?"
      onClose={close}
      actions={
        <>
          <Button onClick={close} disabled={loggingOut}>
            Cancel
          </Button>
          <Button variant="primary" onClick={() => void handleLogout()} disabled={loggingOut}>
            {loggingOut ? 'Logging out…' : 'Log out'}
          </Button>
        </>
      }
    >
      {logoutError ? (
        <p role="alert" className="logout-error">
          Could not reach the server, so you are still logged in. Try again.
        </p>
      ) : (
        <p>You will need your email and password to log back in.</p>
      )}
    </Dialog>
  )
}
