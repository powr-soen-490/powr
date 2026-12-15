// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useId } from 'react'
import { motion } from 'motion/react'

// The highlight slides from the old option to the new one (a shared layout animation).
export function Segmented({
  options,
  value,
  onChange,
  label,
}: {
  options: string[]
  value: string
  onChange?: (option: string) => void
  label?: string
}) {
  const pill = useId()
  return (
    <div className="segmented" role="group" aria-label={label}>
      {options.map((option) => (
        <button
          type="button"
          key={option}
          className={option === value ? 'on' : ''}
          aria-pressed={option === value}
          onClick={() => onChange?.(option)}
        >
          {option === value && (
            <motion.span
              layoutId={pill}
              className="segmented-pill"
              aria-hidden="true"
              transition={{ type: 'spring', stiffness: 500, damping: 38 }}
            />
          )}
          <span className="segmented-label">{option}</span>
        </button>
      ))}
    </div>
  )
}
