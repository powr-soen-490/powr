// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { motion } from 'motion/react'
import { PowrMark } from './PowrMark'

// Full-page branded loading screen, shown while the app checks the session or loads its
// settings: the powr P fills up from the bottom, over and over, above a short message. It
// fades in after a short delay, so a fast load never flashes it.
export function PowrLoader({ message = 'Loading your kitchen…' }: { message?: string }) {
  return (
    <motion.div
      className="powr-loader"
      role="status"
      aria-live="polite"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ delay: 0.15, duration: 0.3 }}
    >
      <PowrMark size={132} />
      <p className="powr-loader-text">{message}</p>
    </motion.div>
  )
}
