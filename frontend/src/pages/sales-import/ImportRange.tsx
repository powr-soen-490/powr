// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { Button } from '../../components/Button'
import { DateField } from '../../components/fields'
import { HISTORY_START, lastFinishedBusinessDay, presetsFor } from './salesDates'

// Which days to import: quick ranges, or any From and To dates, then Start import.
export function ImportRange({
  running,
  disabled,
  again,
  onStart,
}: {
  running: boolean
  // While the latest import is loading or a request is being sent.
  disabled: boolean
  // The last import finished, so the button reads "Import again".
  again: boolean
  onStart: (start: string, end: string) => void
}) {
  // Fixed when the page opens, so the quick ranges still match the end date after midnight.
  const [latestDay] = useState(lastFinishedBusinessDay)
  const [start, setStart] = useState(HISTORY_START)
  const [end, setEnd] = useState(latestDay)
  const rangeError =
    start && end && start > end ? 'Start date must be before the end date.' : undefined

  return (
    <section className="card si-card import-card" aria-label="Import range">
      <h2>Which days to import</h2>
      <p className="label">
        The more history POWR has, the better it learns your busy days. Defaults to everything
        available in Toast.
      </p>
      <div className="si-presets" role="group" aria-label="Quick ranges">
        {presetsFor(latestDay).map((preset) => {
          const on = start === preset.start && end === latestDay
          return (
            <button
              key={preset.label}
              type="button"
              className={on ? 'on' : undefined}
              aria-pressed={on}
              disabled={running}
              onClick={() => {
                setStart(preset.start)
                setEnd(latestDay)
              }}
            >
              {preset.label}
            </button>
          )
        })}
      </div>
      <div className="field-row import-range">
        <DateField
          label="From"
          value={start}
          onChange={setStart}
          min={HISTORY_START}
          max={latestDay}
          disabled={running}
          error={rangeError}
        />
        <DateField
          label="To"
          value={end}
          onChange={setEnd}
          min={HISTORY_START}
          max={latestDay}
          disabled={running}
        />
        <Button
          variant="primary"
          onClick={() => onStart(start, end)}
          disabled={disabled || running || !start || !end || Boolean(rangeError)}
        >
          {again ? 'Import again' : 'Start import'}
        </Button>
      </div>
    </section>
  )
}
