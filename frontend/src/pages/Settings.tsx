// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState, type ReactNode } from 'react'
import { Button } from '../components/Button'
import { Segmented } from '../components/Segmented'
import { PageHeader } from '../layout/PageHeader'
import type { SettingsView } from '../layout/navigation'
import { RestaurantDetails } from './RestaurantDetails'
import { SalesImport } from './SalesImport'

function SettingsRow({ title, description, children, onClick }: {
  title: string
  description?: string
  children?: ReactNode
  onClick?: () => void
}) {
  return (
    <div className="settings-row">
      <div className="settings-row-copy">
        <strong>{title}</strong>
        {description && <span className="label">{description}</span>}
      </div>
      <div className="settings-row-control">
        {children ?? (
          <Button onClick={onClick}>Open</Button>
        )}
      </div>
    </div>
  )
}

// initialView lets a link open Import sales history directly; it only sets the first view.
export function Settings({ initialView = 'main' }: { initialView?: SettingsView }) {
  const [theme, setTheme] = useState('Light')
  const [unit, setUnit] = useState('metric')
  const [view, setView] = useState<SettingsView>(initialView)

  if (view === 'pos') return <SalesImport onBack={() => setView('main')} />
  if (view === 'restaurant') return <RestaurantDetails onBack={() => setView('main')} />

  return (
    <>
      <PageHeader title="Settings" subtitle="Your account, POS connection and preferences" />

      <section className="card settings-panel" aria-label="Settings">
        <SettingsRow
          title="Account Settings"
          description="Manage your profile and restaurant details."
          onClick={() => setView('restaurant')}
        />
        <SettingsRow
          title="POS Settings"
          description="Manage your Toast connection and import your sales history."
          onClick={() => setView('pos')}
        />
        <SettingsRow title="Theme" description="Choose the appearance of POWR.">
          <Segmented label="Theme" options={['Light', 'Dark']} value={theme} onChange={setTheme} />
        </SettingsRow>
        <SettingsRow title="Unit" description="Choose how quantities are displayed.">
          <label className="select-wrap settings-select">
            <span className="visually-hidden">Unit system</span>
            <select className="select" value={unit} onChange={(event) => setUnit(event.target.value)}>
              <option value="metric">Metric</option>
              <option value="imperial">Imperial</option>
            </select>
          </label>
        </SettingsRow>
        <SettingsRow
          title="Other"
          description="Notifications, appearance and other preferences."
        />
      </section>
    </>
  )
}
