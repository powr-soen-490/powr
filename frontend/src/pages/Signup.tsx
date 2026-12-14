// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useRef, useState, type SubmitEvent } from 'react'
import { TransitionLink } from '../components/TransitionLink'
import { AuthError, signup, type AuthUser } from '../api/auth'
import AuthLayout, { SubmitButton, TextField } from '../components/auth/AuthLayout'
import { EULA_VERSION } from '../lib/eula'
import { PasswordChecklist } from '../components/auth/PasswordChecklist'
import { SetupSteps } from '../components/auth/SetupSteps'
import {
  validateEmail,
  validateEula,
  validateFirstName,
  validateLastName,
  validateNewPassword,
} from '../lib/validation'
import { EulaField } from './signup/EulaField'
import {
  firstInvalid,
  NO_ERRORS,
  validateSignup,
  type Field,
  type FieldErrors,
} from './signup/signupForm'

interface SignupProps {
  onSignedUp: (user: AuthUser) => void
}

// Creates only the user's account: the restaurant is added after sign-up.
export function Signup({ onSignedUp }: SignupProps) {
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [eulaAccepted, setEulaAccepted] = useState(false)
  const [errors, setErrors] = useState<FieldErrors>(NO_ERRORS)
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const firstNameRef = useRef<HTMLInputElement>(null)
  const lastNameRef = useRef<HTMLInputElement>(null)
  const emailRef = useRef<HTMLInputElement>(null)
  const passwordRef = useRef<HTMLInputElement>(null)
  const eulaRef = useRef<HTMLInputElement>(null)

  function setError(field: Field, message: string | null) {
    setErrors((current) => ({ ...current, [field]: message }))
  }

  // Once a field shows an error, it is checked again on every change so the error clears as soon as it is fixed.
  function revalidate(field: Field, message: string | null) {
    if (errors[field]) setError(field, message)
  }

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    const nextErrors = validateSignup({ firstName, lastName, email, password, eulaAccepted })
    setErrors(nextErrors)
    setFormError(null)
    const invalid = firstInvalid(nextErrors)
    if (invalid) {
      const fieldRefs = {
        firstName: firstNameRef,
        lastName: lastNameRef,
        email: emailRef,
        password: passwordRef,
        eula: eulaRef,
      }
      fieldRefs[invalid].current?.focus()
      return
    }

    setSubmitting(true)
    try {
      onSignedUp(
        await signup({
          firstName: firstName.trim(),
          lastName: lastName.trim(),
          email: email.trim(),
          password,
          eulaAccepted,
          eulaVersion: EULA_VERSION,
        }),
      )
    } catch (error) {
      setFormError(error instanceof AuthError ? error.message : 'Something went wrong. Try again.')
      firstNameRef.current?.focus()
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Start forecasting what your kitchen needs."
      aside={<SetupSteps current={1} />}
      asideSide="right"
      error={formError ? { title: 'Could not create account', message: formError } : null}
      footer={
        <>
          Already have an account?{' '}
          <TransitionLink to="/login" className="auth-link">
            Log in
          </TransitionLink>
        </>
      }
    >
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <TextField
          id="first-name"
          label="First name"
          type="text"
          autoComplete="given-name"
          placeholder="e.g. John"
          value={firstName}
          error={errors.firstName}
          inputRef={firstNameRef}
          onChange={(value) => {
            setFirstName(value)
            revalidate('firstName', validateFirstName(value))
          }}
        />

        <TextField
          id="last-name"
          label="Last name"
          type="text"
          autoComplete="family-name"
          placeholder="e.g. Doe"
          value={lastName}
          error={errors.lastName}
          inputRef={lastNameRef}
          onChange={(value) => {
            setLastName(value)
            revalidate('lastName', validateLastName(value))
          }}
        />

        <TextField
          id="email"
          label="Work email"
          type="email"
          autoComplete="email"
          placeholder="you@restaurant.com"
          value={email}
          error={errors.email}
          inputRef={emailRef}
          onChange={(value) => {
            setEmail(value)
            revalidate('email', validateEmail(value))
          }}
          onBlur={() => email && setError('email', validateEmail(email))}
        />

        <TextField
          id="password"
          label="Password"
          type="password"
          autoComplete="new-password"
          placeholder="At least 8 characters"
          value={password}
          error={errors.password}
          inputRef={passwordRef}
          onChange={(value) => {
            setPassword(value)
            revalidate('password', validateNewPassword(value))
          }}
          onBlur={() => password && setError('password', validateNewPassword(password))}
        />
        <PasswordChecklist id="password-rules" password={password} />

        <EulaField
          accepted={eulaAccepted}
          error={errors.eula}
          inputRef={eulaRef}
          onAnswer={(accepted) => {
            setEulaAccepted(accepted)
            revalidate('eula', validateEula(accepted))
          }}
        />

        <SubmitButton
          pending={submitting}
          label="Create account"
          pendingLabel="Creating account…"
        />
      </form>
    </AuthLayout>
  )
}
