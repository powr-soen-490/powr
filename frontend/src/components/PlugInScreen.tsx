// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useRef, useState } from 'react'
import { motion } from 'motion/react'
import { CashRegister, Plugs, PlugsConnected } from '@phosphor-icons/react'
import { PowrMark } from './PowrMark'

const EASE = [0.65, 0, 0.35, 1] as const
// After the screen covers the page: when the two cables meet, then how long "Plugged in" stays.
const LINK_MS = 520
const HOLD_MS = 560

interface PlugInScreenProps {
  // Called once the screen covers the page, so the app can open the Toast page behind it.
  onCovered: () => void
  // Called when the animation is over; the parent then removes the screen, which lifts away.
  onDone: () => void
}

// Played on the way to the Toast connection page: a green screen rises, a cable runs from the
// powr P and from the Toast register, the two plugs click together, and the screen lifts to
// show the connection form. Render it inside <AnimatePresence> so the lift (exit) plays.
// App.tsx skips it for "reduce motion".
export function PlugInScreen({ onCovered, onDone }: PlugInScreenProps) {
  const [covered, setCovered] = useState(false)
  const [linked, setLinked] = useState(false)
  const onCoveredRef = useRef(onCovered)
  const onDoneRef = useRef(onDone)
  useEffect(() => {
    onCoveredRef.current = onCovered
    onDoneRef.current = onDone
  })

  useEffect(() => {
    if (!covered) return
    const timer = setTimeout(() => (linked ? onDoneRef.current() : setLinked(true)), linked ? HOLD_MS : LINK_MS)
    return () => clearTimeout(timer)
  }, [covered, linked])

  const Icon = linked ? PlugsConnected : Plugs
  return (
    <motion.div
      className="plugin"
      role="status"
      aria-live="polite"
      initial={{ y: '100%' }}
      animate={{ y: 0 }}
      exit={{ y: '-100%' }}
      transition={{ duration: 0.5, ease: EASE }}
      onAnimationComplete={() => {
        if (covered) return
        setCovered(true)
        onCoveredRef.current()
      }}
    >
      <div className="plugin-link" aria-hidden="true">
        <span className="plugin-tile"><PowrMark tone="white" size={52} progress={1} /></span>
        <span className="plugin-wire">
          <motion.span
            className="plugin-wire-fill"
            initial={{ scaleX: 0 }}
            animate={{ scaleX: covered ? 1 : 0 }}
            transition={{ duration: LINK_MS / 1000, ease: EASE }}
          />
        </span>
        <motion.span
          key={linked ? 'linked' : 'apart'}
          className={`plugin-plug${linked ? ' linked' : ''}`}
          initial={linked ? { scale: 0.6, rotate: -25 } : false}
          animate={{ scale: 1, rotate: 0 }}
          transition={{ type: 'spring', stiffness: 520, damping: 16 }}
        >
          <Icon size={34} weight="duotone" />
        </motion.span>
        <span className="plugin-wire right">
          <motion.span
            className="plugin-wire-fill"
            initial={{ scaleX: 0 }}
            animate={{ scaleX: covered ? 1 : 0 }}
            transition={{ duration: LINK_MS / 1000, ease: EASE }}
          />
        </span>
        <span className="plugin-tile plugin-toast">
          <CashRegister size={30} weight="duotone" />
          <span>Toast</span>
        </span>
      </div>
      <motion.h1
        className="plugin-title"
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.3, duration: 0.4, ease: 'easeOut' }}
      >
        {linked ? 'Toast connection' : 'Plugging in to Toast…'}
      </motion.h1>
      <p className="plugin-detail">Paste your Toast API keys and your sales start flowing into POWR.</p>
    </motion.div>
  )
}
