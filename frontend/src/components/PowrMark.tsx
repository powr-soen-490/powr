// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { motion, useReducedMotion } from 'motion/react'
import markGreen from '../assets/brand/powr-p-green.png'
import markWhite from '../assets/brand/powr-p-white.png'

// The P of the powr logo (with its chef hat) is about half as wide as it is tall.
const MARK_RATIO = 0.5

const FILL_LOOP = {
  clipPath: ['inset(100% 0 0 0)', 'inset(0% 0 0 0)', 'inset(0% 0 0 0)', 'inset(100% 0 0 0)'],
}

interface PowrMarkProps {
  tone?: 'green' | 'white'
  // Height in pixels.
  size?: number
  // 0 to 1: how much of the P is filled. Leave it out for a fill that loops while loading.
  progress?: number
}

// The powr "P" filling up from the bottom like a measuring jug: a faint P with the solid P
// revealed over it. Decorative only, so screen readers skip it; the text beside it says what
// is loading. With "reduce motion" on, the P is shown full and still.
export function PowrMark({ tone = 'green', size = 120, progress }: PowrMarkProps) {
  const reduceMotion = useReducedMotion()
  const src = tone === 'white' ? markWhite : markGreen
  const filled = progress ?? 1

  return (
    <span
      className="powr-mark"
      style={{ width: size * MARK_RATIO, height: size }}
      aria-hidden="true"
    >
      <img className="powr-mark-base" src={src} alt="" />
      {reduceMotion ? (
        <img className="powr-mark-fill" src={src} alt="" />
      ) : progress === undefined ? (
        <motion.img
          className="powr-mark-fill"
          src={src}
          alt=""
          initial={{ clipPath: 'inset(100% 0 0 0)' }}
          animate={FILL_LOOP}
          transition={{
            duration: 2.2,
            times: [0, 0.55, 0.8, 1],
            ease: 'easeInOut',
            repeat: Infinity,
          }}
        />
      ) : (
        <motion.img
          className="powr-mark-fill"
          src={src}
          alt=""
          initial={{ clipPath: 'inset(100% 0 0 0)' }}
          animate={{ clipPath: `inset(${(1 - filled) * 100}% 0 0 0)` }}
          transition={{ duration: 0.45, ease: 'easeOut' }}
        />
      )}
    </span>
  )
}
