// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState, type RefObject } from 'react'
import { FieldError } from '../../components/auth/AuthLayout'
import EulaDialog from '../../components/auth/EulaDialog'

// The "I agree to the End User License Agreement" checkbox; its link opens the agreement.
export function EulaField({
  accepted,
  error,
  inputRef,
  onAnswer,
}: {
  accepted: boolean
  error: string | null
  inputRef: RefObject<HTMLInputElement | null>
  onAnswer: (accepted: boolean) => void
}) {
  const [open, setOpen] = useState(false)

  function answer(value: boolean) {
    onAnswer(value)
    setOpen(false)
  }

  return (
    <>
      <div className="checkbox-field">
        <label className="checkbox-label">
          <input
            ref={inputRef}
            type="checkbox"
            checked={accepted}
            onChange={(event) => onAnswer(event.target.checked)}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? 'eula-error' : undefined}
          />
          <span>
            I agree to the{' '}
            <button type="button" className="auth-link link-button" onClick={() => setOpen(true)}>
              End User License Agreement
            </button>
          </span>
        </label>
        <FieldError id="eula-error" message={error} />
      </div>

      {open && (
        <EulaDialog
          onAccept={() => answer(true)}
          onDecline={() => answer(false)}
          onDismiss={() => setOpen(false)}
        />
      )}
    </>
  )
}
