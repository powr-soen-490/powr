// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { Check } from '@phosphor-icons/react'

// The steps of setting up POWR, in order: signing up, then the setup flow (pages/setup).
const STEPS = [
  { title: 'Create your account', detail: 'About 1 minute' },
  { title: 'Tell us your name', detail: 'So POWR can greet you' },
  { title: 'Connect Toast', detail: 'We import your past sales' },
  { title: 'Add your address', detail: 'Find vendors that deliver to you' },
  { title: 'Add a vendor', detail: 'Who you buy from' },
]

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
export function SetupSteps({ current, states = {}, hidden = [] }: {
  current: number
  states?: Partial<Record<number, StepState>>
  hidden?: number[]
}) {
  const shown = STEPS.map((step, i) => ({ ...step, number: i + 1 })).filter(({ number }) => !hidden.includes(number))
  return (
    <>
      <p className="auth-tagline">Set up your kitchen in <em>{shown.length} steps.</em></p>
      <ol className="auth-steps" aria-label="Set-up steps">
        {shown.map((step, i) => {
          const state = stepState(step.number, current, states[step.number])
          return (
            <li key={step.title} className={`auth-step ${state}`} aria-current={state === 'current' ? 'step' : undefined}>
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
