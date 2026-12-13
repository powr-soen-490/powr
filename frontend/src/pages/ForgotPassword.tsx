// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useRef, useState, type SubmitEvent } from 'react'
import { Link } from 'react-router'
import { AuthError, requestPasswordReset } from '../api/auth'
import AuthLayout, { SubmitButton, TextField } from '../components/auth/AuthLayout'
import { validateEmail } from '../lib/validation'

export function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [emailError, setEmailError] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const [confirmation, setConfirmation] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const emailRef = useRef<HTMLInputElement>(null)

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const error = validateEmail(email)
    setEmailError(error)
    if (error) {
      emailRef.current?.focus()
      return
    }

    setSubmitting(true)
    try {
      setConfirmation(await requestPasswordReset(email.trim()))
    } catch (error) {
      setFormError(error instanceof AuthError ? error.message : 'Something went wrong. Try again.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title={confirmation ? 'Check your email' : 'Forgot password?'}
      subtitle={confirmation ? undefined : 'Enter the email address associated with your account.'}
      error={formError ? { title: 'Could not request a reset', message: formError } : null}
      footer={
        <Link to="/login" className="auth-link">
          Back to login
        </Link>
      }
    >
      <div role="status">{confirmation}</div>
      {!confirmation && (
        <form className="auth-form" onSubmit={submit} noValidate>
          <TextField
            id="reset-email"
            label="Email"
            type="email"
            autoComplete="email"
            placeholder="you@restaurant.com"
            value={email}
            error={emailError}
            inputRef={emailRef}
            onChange={(value) => {
              setEmail(value)
              setEmailError(null)
            }}
          />
          <SubmitButton pending={submitting} label="Send reset link" pendingLabel="Sending…" />
        </form>
      )}
    </AuthLayout>
  )
}
