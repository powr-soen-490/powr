// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { motion } from 'motion/react'
import logo from '../assets/brand/powr-logo-dark.png'

// The four bars echo the bar chart inside the POWR logo: they grow one after the other, like
// a kitchen's week of orders, while a gold line sweeps under the logo.
const BARS = [0.45, 0.7, 0.55, 0.9]

// Full-page branded loading screen, shown while the app checks the session or loads its
// settings. It fades in after a short delay, so a fast load never flashes it. With "reduce
// motion" on, MotionConfig (main.tsx) turns the movement off and only the fade remains.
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
      <motion.img
        className="powr-loader-logo"
        src={logo}
        alt="POWR"
        animate={{ scale: [1, 1.03, 1] }}
        transition={{ duration: 1.6, ease: 'easeInOut', repeat: Infinity }}
      />
      <div className="powr-loader-track" aria-hidden="true">
        <motion.span
          className="powr-loader-sweep"
          animate={{ x: ['-100%', '250%'] }}
          transition={{ duration: 1.3, ease: 'easeInOut', repeat: Infinity }}
        />
      </div>
      <div className="powr-loader-bars" aria-hidden="true">
        {BARS.map((height, index) => (
          <motion.span
            key={index}
            style={{ height: `${height * 100}%` }}
            initial={{ scaleY: 0.2 }}
            animate={{ scaleY: [0.2, 1, 0.2] }}
            transition={{ duration: 1.2, ease: 'easeInOut', repeat: Infinity, delay: index * 0.15 }}
          />
        ))}
      </div>
      <p className="powr-loader-text">{message}</p>
    </motion.div>
  )
}
