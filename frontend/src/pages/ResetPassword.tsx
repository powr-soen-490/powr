// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useRef, useState, type SubmitEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { AuthError, InvalidResetLinkError, resetPassword } from '../api/auth'
import AuthLayout, { SubmitButton, TextField } from '../components/auth/AuthLayout'
import { PasswordChecklist } from '../components/auth/PasswordChecklist'
import { validateNewPassword } from '../lib/validation'

const INVALID_LINK = 'This reset link is invalid or has expired.'

export function ResetPassword({ onReset }: { onReset: () => void }) {
  const { hash, pathname } = useLocation()
  const navigate = useNavigate()
  const [token] = useState(() => new URLSearchParams(hash.slice(1)).get('token'))
  const [invalidLink, setInvalidLink] = useState(!token)
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [passwordError, setPasswordError] = useState<string | null>(null)
  const [confirmationError, setConfirmationError] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const passwordRef = useRef<HTMLInputElement>(null)
  const confirmationRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (hash) void navigate(pathname, { replace: true })
  }, [hash, navigate, pathname])

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!token) return
    setFormError(null)
    const passwordIssue = validateNewPassword(password)
    const confirmationIssue = password !== confirmation ? 'Passwords must match.' : null
    setPasswordError(passwordIssue)
    setConfirmationError(confirmationIssue)
    if (passwordIssue || confirmationIssue) {
      ;(passwordIssue ? passwordRef : confirmationRef).current?.focus()
      return
    }

    setSubmitting(true)
    try {
      await resetPassword(token, password)
      onReset()
      void navigate('/login', { replace: true, state: { passwordReset: true } })
    } catch (error) {
      if (error instanceof InvalidResetLinkError) {
        setInvalidLink(true)
      } else {
        setFormError(
          error instanceof AuthError ? error.message : 'Something went wrong. Try again.',
        )
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Reset your password"
      subtitle={invalidLink ? undefined : 'Choose a new password for your POWR account.'}
      error={formError ? { title: 'Could not reset password', message: formError } : null}
      footer={
        <Link className="auth-link" to="/login">
          Back to login
        </Link>
      }
    >
      {invalidLink ? (
        <>
          <p role="status">{INVALID_LINK}</p>
          <Link className="auth-link" to="/forgot-password">
            Request a new link
          </Link>
        </>
      ) : (
        <form className="auth-form" onSubmit={submit} noValidate>
          <TextField
            id="new-password"
            label="New password"
            type="password"
            autoComplete="new-password"
            placeholder="New password"
            value={password}
            error={passwordError}
            inputRef={passwordRef}
            onChange={(value) => {
              setPassword(value)
              setPasswordError(null)
              setConfirmationError(null)
            }}
          />
          <PasswordChecklist id="reset-password-checks" password={password} />
          <TextField
            id="confirm-password"
            label="Confirm new password"
            type="password"
            autoComplete="new-password"
            placeholder="Confirm new password"
            value={confirmation}
            error={confirmationError}
            inputRef={confirmationRef}
            onChange={(value) => {
              setConfirmation(value)
              setConfirmationError(null)
            }}
          />
          <SubmitButton pending={submitting} label="Reset password" pendingLabel="Resetting…" />
        </form>
      )}
    </AuthLayout>
  )
}
