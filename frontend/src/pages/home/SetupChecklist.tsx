// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { motion } from 'motion/react'
import { ArrowRight } from '@phosphor-icons/react'
import { ToastConnectLink } from '../../components/ToastConnectLink'
import type { SetupStepId } from '../../lib/setupSteps'
import type { SetupStep } from './useSetupStatus'

// A ring that fills as steps are done, with the count in the middle.
function ProgressRing({ done, total }: { done: number; total: number }) {
  const share = total === 0 ? 0 : done / total
  return (
    <div className="setup-ring" role="img" aria-label={`${done} of ${total} steps done`}>
      <svg viewBox="0 0 48 48" width="56" height="56" aria-hidden="true">
        <circle cx="24" cy="24" r="20" className="setup-ring-track" />
        {/* Left out at 0, where its round end would still show as a dot. */}
        {done > 0 && (
          <motion.circle
            cx="24"
            cy="24"
            r="20"
            className="setup-ring-fill"
            initial={{ pathLength: 0 }}
            animate={{ pathLength: share }}
            transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1], delay: 0.2 }}
          />
        )}
      </svg>
      <span aria-hidden="true">
        {done}/{total}
      </span>
    </div>
  )
}

// The reminder on Home of what is left to set up (the setup flow covers the quick steps; mapping
// the menu happens on Menu Mapping). Each step left is a button that goes and does it, and
// "Continue setup" reopens the flow. The card leaves Home once everything is done.
export function SetupChecklist({
  steps,
  onStep,
  onContinue,
}: {
  steps: SetupStep[]
  onStep: (id: SetupStepId) => void
  onContinue?: () => void // left out when the flow isn't for this user
}) {
  const done = steps.filter((step) => step.done).length
  const left = steps.filter((step) => !step.done)
  if (left.length === 0) return null

  return (
    <section className="card setup" aria-labelledby="setup-title">
      <ProgressRing done={done} total={steps.length} />
      <div className="setup-text">
        <h2 id="setup-title" className="setup-title">
          Finish setting up POWR
        </h2>
        <p className="label">
          {left.length} {left.length === 1 ? 'step' : 'steps'} left, so the forecast and orders use
          your restaurant's own data.
        </p>
        <ul className="setup-left" aria-label="Steps left">
          {left.map((step) => (
            <li key={step.id}>
              <StepButton step={step} onStep={onStep} inFlow={onContinue !== undefined} />
            </li>
          ))}
        </ul>
      </div>
      {onContinue && (
        <button type="button" className="btn btn-primary setup-continue" onClick={onContinue}>
          Continue setup <ArrowRight size={18} aria-hidden="true" />
        </button>
      )}
    </section>
  )
}

function StepButton({
  step,
  onStep,
  inFlow,
}: {
  step: SetupStep
  onStep: (id: SetupStepId) => void
  inFlow: boolean
}) {
  // Without the flow, connecting Toast plays the plug-in screen, like every other "Connect Toast".
  if (step.id === 'toast' && !inFlow) {
    return <ToastConnectLink className="setup-chip">{step.title}</ToastConnectLink>
  }
  return (
    <button
      type="button"
      className="setup-chip"
      title={step.detail}
      onClick={() => onStep(step.id)}
    >
      {step.title}
    </button>
  )
}
