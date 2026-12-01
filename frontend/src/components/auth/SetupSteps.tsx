// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { Check } from '@phosphor-icons/react'

const STEPS = [
  { title: 'Create your account', detail: 'About 1 minute' },
  { title: 'Connect Toast', detail: 'We import your past sales' },
  { title: 'Map your best sellers', detail: 'Tell us what goes in each dish' },
]

function stepState(step: number, current: number): 'done' | 'current' | 'todo' {
  if (step < current) return 'done'
  return step === current ? 'current' : 'todo'
}

// The brand panel of the onboarding pages: the three set-up steps, with the current one
// highlighted and the earlier ones ticked. `current` counts from 1.
export function SetupSteps({ current }: { current: 1 | 2 | 3 }) {
  return (
    <>
      <p className="auth-tagline">Set up your kitchen in <em>3 steps.</em></p>
      <ol className="auth-steps" aria-label="Set-up steps">
        {STEPS.map((step, i) => {
          const number = i + 1
          const state = stepState(number, current)
          return (
            <li key={step.title} className={`auth-step ${state}`} aria-current={state === 'current' ? 'step' : undefined}>
              <span className="auth-step-number" aria-hidden="true">
                {state === 'done' ? <Check size={16} weight="bold" /> : number}
              </span>
              <span>
                <strong>{step.title}</strong>
                <span>{state === 'current' ? `You are here · ${step.detail.toLowerCase()}` : step.detail}</span>
              </span>
            </li>
          )
        })}
      </ol>
    </>
  )
}
