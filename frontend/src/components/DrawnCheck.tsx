// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { motion } from 'motion/react'

// A green dot that pops in, then a check mark drawn across it. Marks an order as approved
// (ApproveOrdersCard) and a setup step as done (SetupChecklist).
export function DrawnCheck({ size = 24 }: { size?: number }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" className="drawn-check">
      <motion.circle
        cx="12"
        cy="12"
        r="11"
        className="drawn-check-fill"
        initial={{ scale: 0.4, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        transition={{ type: 'spring', stiffness: 520, damping: 22 }}
      />
      <motion.path
        d="M7 12.5l3.2 3.2L17 9"
        fill="none"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="drawn-check-mark"
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ delay: 0.12, duration: 0.3, ease: 'easeOut' }}
      />
    </svg>
  )
}
