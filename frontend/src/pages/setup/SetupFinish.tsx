// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useRef } from 'react'
import { motion } from 'motion/react'
import { ForkKnife } from '@phosphor-icons/react'
import { DrawnCheck } from '../../components/DrawnCheck'
import type { FlowStep } from './SetupFlow'

const LABELS: Record<FlowStep, { done: string; later: string }> = {
  name: { done: 'Your name is in', later: 'Your name' },
  toast: { done: 'Toast is connected', later: 'Connect Toast' },
  address: { done: 'Your delivery address is saved', later: 'Your delivery address' },
  vendor: { done: 'Your first vendor is added', later: 'Your first vendor' },
}

// The end of the setup flow: each step ticked off with a drawn check, or marked for later, then
// what comes next (mapping the menu, which is too long for a form) and the way to the dashboard.
export function SetupFinish({ steps, onFinish }: {
  steps: { id: FlowStep; done: boolean }[]
  onFinish: () => void
}) {
  const button = useRef<HTMLButtonElement>(null)
  useEffect(() => button.current?.focus(), [])

  return (
    <div className="setup-finish">
      <ul className="setup-summary">
        {steps.map((step, i) => (
          <motion.li
            key={step.id}
            className={step.done ? 'done' : 'later'}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.12 * i, duration: 0.3 }}
          >
            {step.done ? <DrawnCheck size={26} /> : <span className="setup-summary-later" aria-hidden="true" />}
            <span>
              <strong>{step.done ? LABELS[step.id].done : LABELS[step.id].later}</strong>
              {!step.done && <span>Later, from Home</span>}
            </span>
          </motion.li>
        ))}
      </ul>
      <div className="setup-next">
        <ForkKnife size={22} weight="duotone" aria-hidden="true" />
        <p><strong>Next: map your best sellers.</strong> On Menu Mapping, tell POWR what goes into each dish so every sale counts in the forecast.</p>
      </div>
      <button ref={button} type="button" className="auth-button" onClick={onFinish}>Go to your dashboard</button>
    </div>
  )
}
