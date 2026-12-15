// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import {
  getForecastSchedule,
  saveForecastSchedule,
  type ForecastSchedule as Schedule,
} from '../../api/forecast'

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

export function ForecastSchedule({ canEdit }: { canEdit: boolean }) {
  const [schedule, setSchedule] = useState<Schedule | null>(null)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    let active = true
    getForecastSchedule()
      .then((result) => {
        if (active) setSchedule(result)
      })
      .catch(() => {
        if (active) setError("Couldn't load the forecast schedule. Refresh to try again.")
      })
    return () => {
      active = false
    }
  }, [])

  async function save() {
    if (!schedule) return
    setSaving(true)
    setError('')
    setSaved(false)
    try {
      setSchedule(await saveForecastSchedule(schedule))
      setSaved(true)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not save the forecast schedule.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="card st-card" aria-labelledby="st-forecast">
      <h2 id="st-forecast">Forecast schedule</h2>
      <p className="label">Runs at 00:00 UTC, no more than once every 24 hours.</p>
      {!canEdit && <p className="label">Only the owner can change the schedule.</p>}
      {schedule && (
        <>
          <label>
            Frequency{' '}
            <select
              value={schedule.frequency}
              disabled={!canEdit || saving}
              onChange={(event) => {
                const frequency = event.target.value === 'daily' ? 'daily' : 'weekly'
                setSchedule({ ...schedule, frequency })
                setSaved(false)
              }}
            >
              <option value="weekly">Weekly</option>
              <option value="daily">Daily</option>
            </select>
          </label>
          <label>
            Start day{' '}
            <select
              value={schedule.start_day}
              disabled={!canEdit || saving || schedule.frequency === 'daily'}
              onChange={(event) => {
                setSchedule({ ...schedule, start_day: Number(event.target.value) })
                setSaved(false)
              }}
            >
              {DAYS.map((day, index) => (
                <option key={day} value={index}>
                  {day}
                </option>
              ))}
            </select>
          </label>
          {canEdit && (
            <button className="btn btn-secondary" type="button" disabled={saving} onClick={save}>
              Save schedule
            </button>
          )}
        </>
      )}
      {!schedule && !error && <p>Loading schedule...</p>}
      {error && <p role="alert">{error}</p>}
      {saved && <p role="status">Forecast schedule saved.</p>}
    </section>
  )
}
