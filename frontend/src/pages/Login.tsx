// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useRef, useState, type SubmitEvent } from 'react'
import { Link, useLocation } from 'react-router'
import { TransitionLink } from '../components/TransitionLink'
import { ChartLineUp, ClipboardText, Plug } from '@phosphor-icons/react'
import { AuthError, login, type AuthUser } from '../api/auth'
import AuthLayout, { SubmitButton, TextField } from '../components/auth/AuthLayout'
import { validateEmail, validatePassword } from '../lib/validation'

// The left panel: what POWR does, in one line and three points.
const ASIDE = (
  <>
    <p className="auth-tagline">
      Order what your kitchen will use. <em>Waste less.</em>
    </p>
    <ul className="auth-points">
      <li>
        <ChartLineUp size={22} aria-hidden="true" /> Know what your kitchen will use before the
        weekend rush
      </li>
      <li>
        <ClipboardText size={22} aria-hidden="true" /> Supplier orders ready for you to approve
      </li>
      <li>
        <Plug size={22} aria-hidden="true" /> Works with your Toast POS
      </li>
    </ul>
  </>
)

interface LoginProps {
  onLoggedIn: (user: AuthUser) => void
}

export function Login({ onLoggedIn }: LoginProps) {
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [emailError, setEmailError] = useState<string | null>(null)
  const [passwordError, setPasswordError] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const emailRef = useRef<HTMLInputElement>(null)
  const passwordRef = useRef<HTMLInputElement>(null)

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    const nextEmailError = validateEmail(email)
    const nextPasswordError = validatePassword(password)
    setEmailError(nextEmailError)
    setPasswordError(nextPasswordError)
    setFormError(null)
    if (nextEmailError || nextPasswordError) {
      const firstInvalid = nextEmailError ? emailRef : passwordRef
      firstInvalid.current?.focus()
      return
    }

    setSubmitting(true)
    try {
      onLoggedIn(await login(email.trim(), password))
    } catch (error) {
      setFormError(error instanceof AuthError ? error.message : 'Something went wrong. Try again.')
      passwordRef.current?.focus()
      passwordRef.current?.select()
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Log in to see today's orders and forecast."
      aside={ASIDE}
      error={formError ? { title: 'Could not sign in', message: formError } : null}
      footer={
        <>
          New to POWR?{' '}
          <TransitionLink to="/signup" className="auth-link">
            Create an account
          </TransitionLink>
        </>
      }
    >
      {location.state?.passwordReset === true && (
        <p role="status">Password updated. Log in with your new password.</p>
      )}
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <TextField
          id="email"
          label="Email"
          type="email"
          autoComplete="email"
          placeholder="you@restaurant.com"
          value={email}
          error={emailError}
          inputRef={emailRef}
          onChange={(value) => {
            setEmail(value)
            if (emailError) setEmailError(validateEmail(value))
          }}
          onBlur={() => email && setEmailError(validateEmail(email))}
        />

        <TextField
          id="password"
          label="Password"
          type="password"
          autoComplete="current-password"
          placeholder="Your password"
          value={password}
          error={passwordError}
          inputRef={passwordRef}
          onChange={(value) => {
            setPassword(value)
            if (passwordError) setPasswordError(validatePassword(value))
          }}
        />

        <Link to="/forgot-password" className="auth-link forgot-link">
          Forgot password?
        </Link>

        <SubmitButton pending={submitting} label="Log in" pendingLabel="Logging in…" />
      </form>
    </AuthLayout>
  )
}
