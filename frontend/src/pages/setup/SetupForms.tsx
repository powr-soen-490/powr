// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState, type FormEvent, type ReactNode } from 'react'
import { CheckCircle } from '@phosphor-icons/react'
import { connectToast, PosError } from '../../api/pos'
import { createVendor } from '../../api/vendors'
import { FieldError, SubmitButton, TextField } from '../../components/auth/AuthLayout'
import { saveFirstName } from '../../lib/profile'

// The setup flow's forms (see SetupFlow). Each one calls onDone once its step is done, and
// onLater when the owner chooses to do it later.
type StepProps = { onDone: () => void; onLater: () => void }

function Actions({ pending, label, pendingLabel, onLater }: {
  pending: boolean
  label: string
  pendingLabel: string
  onLater: () => void
}) {
  return (
    <div className="setup-actions">
      <SubmitButton pending={pending} label={label} pendingLabel={pendingLabel} />
      <button type="button" className="link-button setup-later" onClick={onLater} disabled={pending}>
        Do this later
      </button>
    </div>
  )
}

// A step that is already done, e.g. Toast connected before: say so and move on.
export function AlreadyDone({ children, onDone }: { children: ReactNode; onDone: () => void }) {
  return (
    <div className="setup-already">
      <p className="setup-already-note" role="status">
        <CheckCircle size={22} weight="duotone" aria-hidden="true" />
        <span>{children}</span>
      </p>
      <button type="button" className="auth-button" onClick={onDone}>Continue</button>
    </div>
  )
}

export function NameStep({ userId, initial, onDone, onLater }: StepProps & { userId: string; initial: string }) {
  const [name, setName] = useState(initial)
  const [error, setError] = useState<string | null>(null)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!name.trim()) {
      setError('Enter your first name, or do this later.')
      return
    }
    saveFirstName(userId, name)
    onDone()
  }

  return (
    <form className="auth-form" onSubmit={submit} noValidate>
      <TextField
        id="setup-first-name"
        label="First name"
        type="text"
        autoComplete="given-name"
        placeholder="Your first name"
        value={name}
        error={error}
        hint="Only you see it, on your dashboard."
        onChange={(value) => {
          setName(value)
          setError(null)
        }}
      />
      <Actions pending={false} label="Continue" pendingLabel="Saving…" onLater={onLater} />
    </form>
  )
}

export function ToastStep({ onDone, onLater }: StepProps) {
  const [clientId, setClientId] = useState('')
  const [secret, setSecret] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!clientId.trim() || !secret) {
      setError('Enter both the client ID and the client secret, or do this later.')
      return
    }
    setPending(true)
    setError(null)
    try {
      // Toast checks the keys and POWR finds the restaurant from them.
      await connectToast(clientId.trim(), secret)
      onDone()
    } catch (failure) {
      setSecret('')
      setError(failure instanceof PosError ? failure.message : 'Something went wrong. Try again.')
    } finally {
      setPending(false)
    }
  }

  return (
    <form className="auth-form" onSubmit={(event) => void submit(event)} noValidate>
      <TextField id="setup-toast-id" label="Client ID" type="text" autoComplete="off" placeholder=""
        value={clientId} error={null} onChange={setClientId} />
      <TextField id="setup-toast-secret" label="Client secret" type="password" autoComplete="new-password"
        placeholder="" value={secret} error={null} hint="For your safety, we never show the saved secret again."
        onChange={setSecret} />
      <FieldError id="setup-toast-error" message={error} />
      <Actions pending={pending} label="Connect Toast" pendingLabel="Checking with Toast…" onLater={onLater} />
    </form>
  )
}

const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'] // 0 = Monday, as the API counts

export function VendorStep({ onDone, onLater }: StepProps) {
  const [name, setName] = useState('')
  const [days, setDays] = useState<number[]>([])
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  function toggle(day: number) {
    setDays((current) => (current.includes(day) ? current.filter((d) => d !== day) : [...current, day].sort()))
    setError(null)
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!name.trim()) return setError('Enter the vendor’s name, or do this later.')
    if (days.length === 0) return setError('Pick at least one day they deliver.')
    setPending(true)
    setError(null)
    try {
      await createVendor({ name: name.trim(), delivery_weekdays: days })
      onDone()
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Something went wrong. Try again.')
    } finally {
      setPending(false)
    }
  }

  return (
    <form className="auth-form" onSubmit={(event) => void submit(event)} noValidate>
      <TextField id="setup-vendor-name" label="Vendor name" type="text" autoComplete="organization"
        placeholder="e.g. Costco" value={name} error={null}
        onChange={(value) => {
          setName(value)
          setError(null)
        }} />
      <fieldset className="setup-days">
        <legend className="field-label">Delivery days</legend>
        <div className="setup-day-list">
          {WEEKDAYS.map((day, i) => (
            <button key={day} type="button" className="setup-day" aria-pressed={days.includes(i)} onClick={() => toggle(i)}>
              {day}
            </button>
          ))}
        </div>
      </fieldset>
      <FieldError id="setup-vendor-error" message={error} />
      <Actions pending={pending} label="Add vendor" pendingLabel="Adding…" onLater={onLater} />
    </form>
  )
}
