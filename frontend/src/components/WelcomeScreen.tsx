// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import { motion } from 'motion/react'
import owrWhite from '../assets/brand/powr-owr-white.png'
import { PowrMark } from './PowrMark'
import { useCurtain } from './useCurtain'

const STEPS = ['Signing you in', 'Loading your restaurant', 'Getting your dashboard ready']
const STEP_MS = 150
// How long the finished logo stays before the screen lifts.
const HOLD_MS = 250
const EASE = [0.65, 0, 0.35, 1] as const
const LOGO_HEIGHT = 112
// "owr" is the rest of the logo after the P (504 × 433 px).
const OWR_WIDTH = Math.round((LOGO_HEIGHT * 504) / 433)

interface WelcomeScreenProps {
  title: string
  name?: string
  // Called once the screen fully covers the page, so the app can swap login for the dashboard
  // behind it.
  onCovered: () => void
  // Called after the last step; the parent then removes the screen, which lifts away.
  onDone: () => void
}

// Played once after logging in or signing up: a green curtain rises over the form and greets
// the restaurant. The powr P fills up as each loading step is ticked, then "owr" slides out
// beside it to complete the logo, and the curtain lifts to show the dashboard. It lasts about a
// second, and a click or Esc lifts it at once (see useCurtain). Render it inside
// <AnimatePresence> so the lift (exit) plays. App.tsx skips it for "reduce motion".
export function WelcomeScreen({ title, name, onCovered, onDone }: WelcomeScreenProps) {
  const { covered, cover, end } = useCurtain(onCovered, onDone)
  const [done, setDone] = useState(0)

  const finished = done >= STEPS.length
  useEffect(() => {
    if (!covered) return
    const timer = setTimeout(
      () => (finished ? end() : setDone((count) => count + 1)),
      finished ? HOLD_MS : STEP_MS,
    )
    return () => clearTimeout(timer)
  }, [covered, done, finished, end])

  return (
    <motion.div
      className="welcome"
      role="status"
      aria-live="polite"
      initial={{ y: '100%' }}
      animate={{ y: 0 }}
      exit={{ y: '-100%' }}
      transition={{ duration: 0.5, ease: EASE }}
      onAnimationComplete={cover}
      onClick={end}
    >
      <motion.div
        className="welcome-logo"
        aria-label="powr"
        role="img"
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2, duration: 0.4, ease: 'easeOut' }}
      >
        <PowrMark
          tone="white"
          size={LOGO_HEIGHT}
          progress={(done + (covered ? 0.35 : 0)) / (STEPS.length + 0.35)}
        />
        <motion.span
          className="welcome-owr"
          aria-hidden="true"
          initial={{ width: 0 }}
          animate={{ width: finished ? OWR_WIDTH : 0 }}
          transition={{ duration: 0.25, ease: EASE }}
        >
          <motion.img
            src={owrWhite}
            alt=""
            style={{ height: LOGO_HEIGHT }}
            initial={{ x: -40, opacity: 0 }}
            animate={finished ? { x: 0, opacity: 1 } : { x: -40, opacity: 0 }}
            transition={{ duration: 0.25, ease: EASE }}
          />
        </motion.span>
      </motion.div>
      <motion.h1
        className="welcome-title"
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.3, duration: 0.35, ease: 'easeOut' }}
      >
        {title}
        {name && (
          <>
            , <span className="welcome-name">{name}</span>
          </>
        )}
      </motion.h1>
      <ul className="welcome-steps">
        {STEPS.map((step, index) => (
          <motion.li
            key={step}
            className={index < done ? 'done' : undefined}
            initial={{ opacity: 0, x: -10 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.35 + index * 0.05, duration: 0.25 }}
          >
            <span className="welcome-check" aria-hidden="true">
              {index < done ? (
                <svg viewBox="0 0 16 16">
                  <motion.path
                    d="M3.5 8.5l3 3 6-7"
                    initial={{ pathLength: 0 }}
                    animate={{ pathLength: 1 }}
                    transition={{ duration: 0.25 }}
                  />
                </svg>
              ) : (
                <span className="welcome-dot" />
              )}
            </span>
            {step}
          </motion.li>
        ))}
      </ul>
    </motion.div>
  )
}
