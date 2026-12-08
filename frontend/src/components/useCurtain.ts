// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useCallback, useEffect, useRef, useState } from 'react'

// The shared logic of the full-screen curtains (WelcomeScreen, PlugInScreen): the curtain rises,
// tells the app it covers the page (onCovered, so the next page can be put behind it), plays
// for a moment, then tells the app it is over (onDone, so the app removes it and it lifts).
// A click or Esc ends it at once, so it never holds the user up. Each callback runs only once,
// even when the timer and a click both end it.
export function useCurtain(onCovered: () => void, onDone: () => void) {
  const [covered, setCovered] = useState(false)
  const callbacks = useRef({ onCovered, onDone })
  useEffect(() => {
    callbacks.current = { onCovered, onDone }
  })
  const progress = useRef({ covered: false, ended: false })

  // Pass to the curtain's onAnimationComplete: the rise is over, so the page is covered.
  const cover = useCallback(() => {
    if (progress.current.covered) return
    progress.current.covered = true
    setCovered(true)
    callbacks.current.onCovered()
  }, [])

  // Ends the curtain, also before it has finished rising (then the next page is put behind it
  // first).
  const end = useCallback(() => {
    if (progress.current.ended) return
    cover()
    progress.current.ended = true
    callbacks.current.onDone()
  }, [cover])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') end()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [end])

  return { covered, cover, end }
}
