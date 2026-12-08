// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState, type ReactNode } from 'react'
import { MapPin, Moon, Plug, Sun } from '@phosphor-icons/react'
import type { AuthUser } from '../api/auth'
import { getRestaurant, type Address } from '../api/restaurant'
import type { SettingsView } from '../layout/navigation'
import { describeImport, usePosStatus } from '../layout/usePosStatus'
import { saveTheme, useTheme } from '../lib/theme'
import { RestaurantDetails } from './RestaurantDetails'
import { AccountCard } from './settings/AccountCard'
import { ForecastSchedule } from './settings/ForecastSchedule'
import { SalesImport } from './SalesImport'
import './Settings.css'

function Row({ title, description, children }: { title: string; description: string; children: ReactNode }) {
  return (
    <div className="st-row">
      <div>
        <strong>{title}</strong>
        <span className="label">{description}</span>
      </div>
      {children}
    </div>
  )
}

// Two or three options side by side, with an optional icon each, like the Segmented control.
function Choice<T extends string>({ label, value, options, onChange }: {
  label: string
  value: T
  options: { value: T; text: string; icon?: ReactNode }[]
  onChange: (value: T) => void
}) {
  return (
    <div className="st-choice" role="group" aria-label={label}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          className={option.value === value ? 'on' : ''}
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
        >
          {option.icon}
          {option.text}
        </button>
      ))}
    </div>
  )
}

// The connection every forecast depends on, first on the page.
function ToastCard({ onImport }: { onImport: () => void }) {
  const status = usePosStatus()
  if (!status) return null

  if (status.kind === 'not-connected') {
    return (
      <section className="st-toast off" aria-label="Toast POS">
        <span className="st-toast-icon" aria-hidden="true"><Plug size={26} weight="duotone" /></span>
        <div className="st-toast-text">
          <div className="st-toast-title"><strong>Toast POS</strong><span className="st-pill off">Not connected</span></div>
          <span>Connect Toast so POWR can read your sales and forecast what you'll use.</span>
        </div>
        <a className="btn st-toast-primary" href="/settings/pos">Connect Toast</a>
      </section>
    )
  }

  const { tone, detail } = describeImport(status.latest)
  const parts = [status.location ? `Linked to “${status.location}”` : null, detail.charAt(0).toLowerCase() + detail.slice(1)]
  return (
    <section className="st-toast" aria-label="Toast POS">
      <span className="st-toast-icon" aria-hidden="true"><Plug size={26} weight="duotone" /></span>
      <div className="st-toast-text">
        <div className="st-toast-title">
          <strong>Toast POS</strong>
          <span className={`st-pill ${tone}`}>{tone === 'warning' ? 'Needs attention' : 'Connected'}</span>
        </div>
        <span>{parts.filter(Boolean).join(' · ')}</span>
      </div>
      <div className="st-toast-actions">
        <button type="button" className="btn st-toast-secondary" onClick={onImport}>Import sales</button>
        <a className="btn st-toast-primary" href="/settings/pos">Manage connection</a>
      </div>
    </section>
  )
}

function formatAddress(address: Address): string {
  const street = [address.address_line1, address.address_line2].filter(Boolean).join(', ')
  return `${street}, ${address.city}, ${address.region} ${address.postal_code}`
}

// The restaurant's address (issue #186): the vendor marketplace shows the vendors that deliver to it.
// Only the owner changes it, like the other restaurant-wide settings.
function AddressCard({ canEdit, onEdit }: { canEdit: boolean; onEdit: () => void }) {
  // undefined while loading; 'error' when it could not be loaded, which must not look like "Not added"
  const [address, setAddress] = useState<Address | null | 'error' | undefined>(undefined)

  useEffect(() => {
    let active = true
    getRestaurant()
      .then((restaurant) => { if (active) setAddress(restaurant.address) })
      .catch(() => { if (active) setAddress('error') })
    return () => { active = false }
  }, [])

  let text: ReactNode
  if (address === undefined) text = 'Loading…'
  else if (address === 'error') text = <span className="st-empty">Couldn't load the address. Refresh the page to try again.</span>
  else if (address === null) text = <span className="st-empty">Not added</span>
  else text = formatAddress(address)

  return (
    <section className="card st-card" aria-labelledby="st-address">
      <header className="st-card-head">
        <h2 id="st-address">Delivery address</h2>
        {canEdit && address !== undefined && address !== 'error' && (
          <button type="button" className="btn btn-secondary" onClick={onEdit}>
            <MapPin size={18} aria-hidden="true" /> {address ? 'Edit address' : 'Add address'}
          </button>
        )}
      </header>
      <p className="st-address">
        {text}
        <span className="label">
          The vendor marketplace shows the vendors that deliver here.
          {!canEdit && ' Only the owner can change it.'}
        </span>
      </p>
    </section>
  )
}

// initialView lets a link open Import sales history directly; it only sets the first view.
export function Settings({ initialView = 'main', user }: { initialView?: SettingsView; user?: AuthUser }) {
  const theme = useTheme()
  const [unit, setUnit] = useState<'metric' | 'us'>('metric')
  const [view, setView] = useState<SettingsView>(initialView)

  if (view === 'pos') return <SalesImport onBack={() => setView('main')} />
  if (view === 'restaurant') return <RestaurantDetails onBack={() => setView('main')} />

  return (
    <div className="st-page">
      <header className="st-header">
        {user?.restaurant_name && <p className="st-kicker">{user.restaurant_name}</p>}
        <h1>Settings</h1>
        <p className="subtitle">Your restaurant, your Toast connection and how POWR looks.</p>
      </header>

      <ToastCard onImport={() => setView('pos')} />

      {user && <AccountCard user={user} />}

      {user?.restaurant_id !== null && (
        <AddressCard canEdit={user?.role === 'owner'} onEdit={() => setView('restaurant')} />
      )}

      {user?.restaurant_id && <ForecastSchedule key={user.restaurant_id} canEdit={user.role === 'owner'} />}

      <section className="card st-card" aria-labelledby="st-preferences">
        <h2 id="st-preferences">Preferences</h2>
        <Row title="Units" description="How weights show across POWR">
          <Choice
            label="Units"
            value={unit}
            onChange={setUnit}
            options={[{ value: 'metric', text: 'Metric (kg)' }, { value: 'us', text: 'US (lb)' }]}
          />
        </Row>
        <Row title="Theme" description="Dark is easier on the eyes in a dim kitchen">
          <Choice
            label="Theme"
            value={theme}
            onChange={saveTheme}
            options={[
              { value: 'light', text: 'Light', icon: <Sun size={18} aria-hidden="true" /> },
              { value: 'dark', text: 'Dark', icon: <Moon size={18} aria-hidden="true" /> },
            ]}
          />
        </Row>
      </section>
    </div>
  )
}
