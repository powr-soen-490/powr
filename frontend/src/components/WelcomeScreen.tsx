// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useRef, useState } from 'react'
import { motion } from 'motion/react'
import owrWhite from '../assets/brand/powr-owr-white.png'
import { PowrMark } from './PowrMark'

const STEPS = ['Signing you in', 'Loading your restaurant', 'Getting your dashboard ready']
const STEP_MS = 420
// How long the finished logo stays before the screen lifts.
const HOLD_MS = 750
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
// beside it to complete the logo, and the curtain lifts to show the dashboard. Render it inside
// <AnimatePresence> so the lift (exit) plays. App.tsx skips it for "reduce motion".
export function WelcomeScreen({ title, name, onCovered, onDone }: WelcomeScreenProps) {
  const [covered, setCovered] = useState(false)
  const [done, setDone] = useState(0)
  const onCoveredRef = useRef(onCovered)
  const onDoneRef = useRef(onDone)
  useEffect(() => {
    onCoveredRef.current = onCovered
    onDoneRef.current = onDone
  })

  const finished = done >= STEPS.length
  useEffect(() => {
    if (!covered) return
    const timer = setTimeout(
      () => (finished ? onDoneRef.current() : setDone((count) => count + 1)),
      finished ? HOLD_MS : STEP_MS,
    )
    return () => clearTimeout(timer)
  }, [covered, done, finished])

  return (
    <motion.div
      className="welcome"
      role="status"
      aria-live="polite"
      initial={{ y: '100%' }}
      animate={{ y: 0 }}
      exit={{ y: '-100%' }}
      transition={{ duration: 0.55, ease: EASE }}
      onAnimationComplete={() => {
        if (covered) return
        setCovered(true)
        onCoveredRef.current()
      }}
    >
      <motion.div
        className="welcome-logo"
        aria-label="powr"
        role="img"
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.3, duration: 0.5, ease: 'easeOut' }}
      >
        <PowrMark tone="white" size={LOGO_HEIGHT} progress={(done + (covered ? 0.35 : 0)) / (STEPS.length + 0.35)} />
        <motion.span
          className="welcome-owr"
          aria-hidden="true"
          initial={{ width: 0 }}
          animate={{ width: finished ? OWR_WIDTH : 0 }}
          transition={{ duration: 0.5, ease: EASE }}
        >
          <motion.img
            src={owrWhite}
            alt=""
            style={{ height: LOGO_HEIGHT }}
            initial={{ x: -40, opacity: 0 }}
            animate={finished ? { x: 0, opacity: 1 } : { x: -40, opacity: 0 }}
            transition={{ duration: 0.5, ease: EASE }}
          />
        </motion.span>
      </motion.div>
      <motion.h1
        className="welcome-title"
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.45, duration: 0.45, ease: 'easeOut' }}
      >
        {title}
        {name && <>, <span className="welcome-name">{name}</span></>}
      </motion.h1>
      <ul className="welcome-steps">
        {STEPS.map((step, index) => (
          <motion.li
            key={step}
            className={index < done ? 'done' : undefined}
            initial={{ opacity: 0, x: -10 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.6 + index * 0.1, duration: 0.35 }}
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
