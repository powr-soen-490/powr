// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState, type FormEvent, type ReactNode } from 'react'
import { CheckCircle } from '@phosphor-icons/react'
import { connectToast, PosError } from '../../api/pos'
import { createVendor } from '../../api/vendors'
import { createRestaurant } from '../../api/restaurant'
import { setCurrentRestaurant, type AuthUser } from '../../api/auth'
import { Select } from '../../components/fields'
import { FieldError, SubmitButton, TextField } from '../../components/auth/AuthLayout'
import { CredentialsForm } from '../toast-settings/ToastParts'

// The setup flow's forms (see SetupFlow). Each one calls onDone once its step is done, and
// onLater when the owner chooses to do it later.
type StepProps = { onDone: () => void; onLater: () => void }

function Actions({
  pending,
  label,
  pendingLabel,
  onLater,
}: {
  pending: boolean
  label: string
  pendingLabel: string
  onLater: () => void
}) {
  return (
    <div className="setup-actions">
      <SubmitButton pending={pending} label={label} pendingLabel={pendingLabel} />
      <button
        type="button"
        className="link-button setup-later"
        onClick={onLater}
        disabled={pending}
      >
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
      <button type="button" className="auth-button" onClick={onDone}>
        Continue
      </button>
    </div>
  )
}

// The time zones of the US and Canada, west to east.
const TIME_ZONES: { value: string; label: string }[] = [
  { value: 'Pacific/Honolulu', label: 'Hawaii (Honolulu)' },
  { value: 'America/Anchorage', label: 'Alaska (Anchorage)' },
  { value: 'America/Vancouver', label: 'Pacific (Vancouver)' },
  { value: 'America/Los_Angeles', label: 'Pacific (Los Angeles)' },
  { value: 'America/Edmonton', label: 'Mountain (Edmonton)' },
  { value: 'America/Denver', label: 'Mountain (Denver)' },
  { value: 'America/Phoenix', label: 'Mountain, no daylight saving (Phoenix)' },
  { value: 'America/Regina', label: 'Central, no daylight saving (Regina)' },
  { value: 'America/Winnipeg', label: 'Central (Winnipeg)' },
  { value: 'America/Chicago', label: 'Central (Chicago)' },
  { value: 'America/Toronto', label: 'Eastern (Toronto, Montreal)' },
  { value: 'America/New_York', label: 'Eastern (New York)' },
  { value: 'America/Halifax', label: 'Atlantic (Halifax)' },
  { value: 'America/St_Johns', label: 'Newfoundland (St. John’s)' },
]

const CURRENCIES = [
  { value: 'CAD', label: 'Canadian dollar (CAD)' },
  { value: 'USD', label: 'US dollar (USD)' },
]

// Older names some devices still report, for zones in the list.
const SAME_ZONE: Record<string, string> = {
  'America/Montreal': 'America/Toronto',
  'US/Eastern': 'America/New_York',
}

// The device's time zone when it is one of the list, Toronto otherwise.
function deviceTimeZone(): string {
  let zone = 'America/Toronto'
  try {
    zone = Intl.DateTimeFormat().resolvedOptions().timeZone || zone
  } catch {
    // keep Toronto
  }
  zone = SAME_ZONE[zone] ?? zone
  return TIME_ZONES.some((z) => z.value === zone) ? zone : 'America/Toronto'
}

// Adds the user's restaurant and makes it the one they work in; onCreated gets the user with it.
// There is no "do this later": every other step, and the dashboard, need the restaurant.
export function RestaurantStep({ onCreated }: { onCreated: (user: AuthUser) => void }) {
  const [initialZone] = useState(deviceTimeZone)
  const [name, setName] = useState('')
  const [timeZone, setTimeZone] = useState(initialZone)
  // Dollars of the country the time zone is in.
  const [currency, setCurrency] = useState(CANADIAN_ZONES.has(initialZone) ? 'CAD' : 'USD')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!name.trim()) {
      setError('Enter your restaurant’s name.')
      return
    }
    setPending(true)
    setError(null)
    try {
      const restaurant = await createRestaurant({
        name: name.trim(),
        time_zone: timeZone,
        currency,
      })
      onCreated(await setCurrentRestaurant(restaurant.id))
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Something went wrong. Try again.')
      setPending(false)
    }
  }

  return (
    <form className="auth-form" onSubmit={(event) => void submit(event)} noValidate>
      <TextField
        id="setup-restaurant-name"
        label="Restaurant name"
        type="text"
        autoComplete="organization"
        placeholder="e.g. Mykonos Grill"
        value={name}
        error={error}
        onChange={(value) => {
          setName(value)
          setError(null)
        }}
      />
      <Select label="Time zone" value={timeZone} options={TIME_ZONES} onChange={setTimeZone} />
      <Select label="Currency" value={currency} options={CURRENCIES} onChange={setCurrency} />
      <SubmitButton pending={pending} label="Add restaurant" pendingLabel="Adding…" />
    </form>
  )
}

const CANADIAN_ZONES = new Set([
  'America/Vancouver',
  'America/Edmonton',
  'America/Regina',
  'America/Winnipeg',
  'America/Toronto',
  'America/Halifax',
  'America/St_Johns',
])

// The Toast page's credentials form, with "Do this later" under it.
export function ToastStep({ onDone, onLater }: StepProps) {
  const [clientId, setClientId] = useState('')
  const [secret, setSecret] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit() {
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
    <CredentialsForm
      clientId={clientId}
      onClientId={setClientId}
      clientSecret={secret}
      onClientSecret={setSecret}
      connected={false}
      busy={pending}
      disabled={pending}
      onSubmit={() => void submit()}
      beforeSubmit={<FieldError id="setup-toast-error" message={error} />}
    >
      <button type="button" className="link-button setup-later" onClick={onLater}>
        Do this later
      </button>
    </CredentialsForm>
  )
}

const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'] // 0 = Monday, as the API counts

export function VendorStep({ onDone, onLater }: StepProps) {
  const [name, setName] = useState('')
  const [days, setDays] = useState<number[]>([])
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  function toggle(day: number) {
    setDays((current) =>
      current.includes(day) ? current.filter((d) => d !== day) : [...current, day].sort(),
    )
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
      <TextField
        id="setup-vendor-name"
        label="Vendor name"
        type="text"
        autoComplete="organization"
        placeholder="e.g. Costco"
        value={name}
        error={null}
        onChange={(value) => {
          setName(value)
          setError(null)
        }}
      />
      <fieldset className="setup-days">
        <legend className="field-label">Delivery days</legend>
        <div className="setup-day-list">
          {WEEKDAYS.map((day, i) => (
            <button
              key={day}
              type="button"
              className="setup-day"
              aria-pressed={days.includes(i)}
              onClick={() => toggle(i)}
            >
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
