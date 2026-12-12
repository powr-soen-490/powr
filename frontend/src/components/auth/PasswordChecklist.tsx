// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { CheckCircle, Circle } from '@phosphor-icons/react'
import { passwordChecks } from '../../lib/validation'

// The password rules under the sign-up field, each ticking green as the owner types.
export function PasswordChecklist({ id, password }: { id: string; password: string }) {
  return (
    <ul id={id} className="password-checks" aria-label="Requirements">
      {passwordChecks(password).map((check) => (
        <li key={check.label} className={check.met ? 'met' : undefined}>
          {check.met ? (
            <CheckCircle size={18} weight="fill" aria-hidden="true" />
          ) : (
            <Circle size={18} aria-hidden="true" />
          )}
          {check.label}
          <span className="visually-hidden">{check.met ? ' (done)' : ' (not yet)'}</span>
        </li>
      ))}
    </ul>
  )
}
