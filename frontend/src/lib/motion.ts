// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { flushSync } from 'react-dom'

// True when the user asked their system for less motion, or when we can't tell (for example in
// tests): then animations are skipped and values show at once.
export function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return true
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

type ViewTransitionDocument = Document & {
  startViewTransition?: (update: () => void | Promise<void>) => unknown
}

// Runs a state update inside a browser view transition, so the old and new screens animate
// into each other (see styles/motion.css). Browsers without the View Transitions API, and
// users who prefer less motion, get the update straight away.
export function withViewTransition(update: () => void): void {
  const doc = document as ViewTransitionDocument
  if (typeof doc.startViewTransition !== 'function' || prefersReducedMotion()) {
    update()
    return
  }
  doc.startViewTransition(() => flushSync(update))
}

// Like withViewTransition, for router navigations. React Router applies a navigation as a
// React transition, so it isn't on screen when `navigate` returns; the view transition waits
// until the page actually changes (or at most 300 ms) before taking its "after" picture.
export function withRouteTransition(navigate: () => void): void {
  const doc = document as ViewTransitionDocument
  if (typeof doc.startViewTransition !== 'function' || prefersReducedMotion()) {
    navigate()
    return
  }
  doc.startViewTransition(() => new Promise<void>((resolve) => {
    const root = document.getElementById('root') ?? document.body
    const done = () => {
      observer.disconnect()
      clearTimeout(timeout)
      // Resolve after the current task, so React finishes writing the new page. (No
      // requestAnimationFrame here: the browser pauses frames while this callback runs.)
      setTimeout(resolve, 0)
    }
    const observer = new MutationObserver(done)
    const timeout = setTimeout(done, 300)
    observer.observe(root, { childList: true, subtree: true })
    navigate()
  }))
}

// Splits "$1,230" into "$", 1230, "" so the number can be animated and put back together
// the same way. Returns null when the text has no number in it.
export function splitNumber(text: string): { prefix: string; value: number; suffix: string; decimals: number } | null {
  const match = /^(\D*?)(\d[\d,]*(?:\.\d+)?)(.*)$/.exec(text)
  if (!match) return null
  const [, prefix, digits, suffix] = match
  const decimals = digits.includes('.') ? digits.split('.')[1].length : 0
  return { prefix, value: Number(digits.replace(/,/g, '')), suffix, decimals }
}

export function formatNumber(value: number, decimals: number, grouped: boolean): string {
  return value.toLocaleString('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
    useGrouping: grouped,
  })
}
