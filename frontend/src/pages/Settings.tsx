// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState, type ReactNode } from 'react'
import { Moon, Plug, Sun } from '@phosphor-icons/react'
import type { AuthUser } from '../api/auth'
import type { SettingsView } from '../layout/navigation'
import { describeImport, usePosStatus } from '../layout/usePosStatus'
import { initials } from '../lib/initials'
import { PictureError, restaurantPictureKey, savePicture, squarePicture, usePicture } from '../lib/pictures'
import { saveFirstName, useFirstName } from '../lib/profile'
import { saveTheme, useTheme } from '../lib/theme'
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

// The name Home greets you with. Kept in this browser until the account API stores it (#192).
function FirstNameField({ userId }: { userId: string }) {
  const saved = useFirstName(userId)
  const [draft, setDraft] = useState<string | null>(null)
  const [justSaved, setJustSaved] = useState(false)
  const value = draft ?? saved
  const changed = value.trim() !== saved

  return (
    <form
      className="st-name"
      onSubmit={(event) => {
        event.preventDefault()
        saveFirstName(userId, value)
        setDraft(null)
        setJustSaved(true)
      }}
    >
      <label htmlFor="st-first-name">Your first name</label>
      <div className="st-name-row">
        <input
          id="st-first-name"
          className="input"
          autoComplete="given-name"
          placeholder="e.g. Marco"
          maxLength={50}
          value={value}
          onChange={(event) => {
            setDraft(event.target.value)
            setJustSaved(false)
          }}
        />
        <button type="submit" className="btn btn-primary" disabled={!changed}>Save</button>
      </div>
      <span className="label" role="status">
        {justSaved && !changed ? 'Saved. Home now greets you by name.' : 'Home greets you with it.'}
      </span>
    </form>
  )
}

// The photo the left menu shows instead of the restaurant's initials. Kept in this browser
// until the API stores it (#192).
function RestaurantPhotoField({ restaurantId, name }: { restaurantId: string; name: string }) {
  const key = restaurantPictureKey(restaurantId)
  const photo = usePicture(key)
  const [error, setError] = useState<string | null>(null)

  async function choose(file: File) {
    setError(null)
    try {
      if (!savePicture(key, await squarePicture(file, 160))) setError('This browser has no room left to keep the photo.')
    } catch (problem) {
      setError(problem instanceof PictureError ? problem.message : 'That picture could not be opened. Try a JPG or PNG.')
    }
  }

  return (
    <div className="st-photo">
      <span className="st-photo-preview" aria-hidden="true">{photo ? <img src={photo} alt="" /> : initials(name)}</span>
      <div className="st-photo-text">
        <strong>Restaurant photo</strong>
        <span className="label">Shown in the menu on the left. A square photo works best.</span>
        <div className="actions">
          <label className="btn btn-secondary st-photo-upload">
            {photo ? 'Replace photo' : 'Upload photo'}
            <input
              type="file"
              accept="image/*"
              className="visually-hidden"
              onChange={(event) => {
                const file = event.target.files?.[0]
                event.target.value = '' // So choosing the same file again still triggers a change.
                if (file) void choose(file)
              }}
            />
          </label>
          {photo && (
            <button type="button" className="btn btn-ghost" onClick={() => savePicture(key, null)}>Remove photo</button>
          )}
        </div>
        {error && <span role="alert" className="field-error">{error}</span>}
      </div>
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

// initialView lets a link open Import sales history directly; it only sets the first view.
export function Settings({ initialView = 'main', user }: { initialView?: SettingsView; user?: AuthUser }) {
  const theme = useTheme()
  const [unit, setUnit] = useState<'metric' | 'us'>('metric')
  const [view, setView] = useState<SettingsView>(initialView)

  if (view === 'pos') return <SalesImport onBack={() => setView('main')} />

  return (
    <div className="st-page">
      <header className="st-header">
        {user?.restaurant_name && <p className="st-kicker">{user.restaurant_name}</p>}
        <h1>Settings</h1>
        <p className="subtitle">Your restaurant, your Toast connection and how POWR looks.</p>
      </header>

      <ToastCard onImport={() => setView('pos')} />

      {user && (
        <section className="card st-card" aria-labelledby="st-account">
          <h2 id="st-account">Restaurant &amp; account</h2>
          <dl className="st-facts">
            {user.restaurant_name && <div><dt>Restaurant</dt><dd>{user.restaurant_name}</dd></div>}
            <div><dt>Email</dt><dd>{user.email}</dd></div>
            <div><dt>Role</dt><dd className="st-role">{user.role === 'owner' ? 'Owner' : 'Kitchen manager'}</dd></div>
          </dl>
          <RestaurantPhotoField restaurantId={user.restaurant_id} name={user.restaurant_name ?? user.email} />
          <FirstNameField userId={user.user_id} />
        </section>
      )}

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
