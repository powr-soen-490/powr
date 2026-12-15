// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { Check } from '@phosphor-icons/react'
import { ACCOUNT_STEP, FLOW_STEPS, STEP_TEXT } from '../../lib/setupSteps'

// The steps of setting up POWR, in order: signing up, then the setup flow (pages/setup).
const STEPS = [ACCOUNT_STEP, ...FLOW_STEPS.map((step) => STEP_TEXT[step].panel)]

export type StepState = 'done' | 'current' | 'skipped' | 'todo'

function stepState(step: number, current: number, given: StepState | undefined): StepState {
  if (step === current) return 'current'
  if (given) return given
  return step < current ? 'done' : 'todo'
}

function detailFor(state: StepState, detail: string): string {
  // Lower-case only the first letter, so names like POWR keep their capitals.
  if (state === 'current') return `You are here · ${detail[0].toLowerCase()}${detail.slice(1)}`
  if (state === 'skipped') return 'Skipped · you can do it later'
  return detail
}

// The brand panel of the onboarding pages: every set-up step, with the current one highlighted
// and the earlier ones ticked. `current` counts from 1 (past the last step when all are behind).
// `states` overrides a step's state, e.g. one the owner skipped or already did; a step left out
// of the flow is left out here too (`hidden`).
export function SetupSteps({
  current,
  states = {},
  hidden = [],
}: {
  current: number
  states?: Partial<Record<number, StepState>>
  hidden?: number[]
}) {
  const shown = STEPS.map((step, i) => ({ ...step, number: i + 1 })).filter(
    ({ number }) => !hidden.includes(number),
  )
  return (
    <>
      <p className="auth-tagline">
        Set up your kitchen in <em>{shown.length} steps.</em>
      </p>
      <ol className="auth-steps" aria-label="Set-up steps">
        {shown.map((step, i) => {
          const state = stepState(step.number, current, states[step.number])
          return (
            <li
              key={step.title}
              className={`auth-step ${state}`}
              aria-current={state === 'current' ? 'step' : undefined}
            >
              {/* The check and the number are pictures, so screen readers hear the state in words. */}
              <span className="visually-hidden">
                {state === 'done' ? 'Done: ' : state === 'todo' ? 'To do: ' : ''}
              </span>
              <span className="auth-step-number" aria-hidden="true">
                {state === 'done' ? <Check size={16} weight="bold" /> : i + 1}
              </span>
              <span>
                <strong>{step.title}</strong>
                <span>{detailFor(state, step.detail)}</span>
              </span>
            </li>
          )
        })}
      </ol>
    </>
  )
}
