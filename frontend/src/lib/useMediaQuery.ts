// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useSyncExternalStore } from 'react'

// Screens this wide or narrower get the phone layout: a top bar and tabs at the bottom instead
// of the sidebar (see MobileNav).
export const PHONE_QUERY = '(max-width: 760px)'

function readQuery(query: string): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return false
  return window.matchMedia(query).matches
}

// Whether a CSS media query matches, kept up to date as the window is resized. False where it
// can't be read (for example in tests), so the desktop layout shows.
export function useMediaQuery(query: string): boolean {
  return useSyncExternalStore(
    (onChange) => {
      if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return () => {}
      const list = window.matchMedia(query)
      // Test stubs and old browsers may lack the listener methods.
      if (typeof list.addEventListener !== 'function') return () => {}
      list.addEventListener('change', onChange)
      return () => list.removeEventListener('change', onChange)
    },
    () => readQuery(query),
    () => false,
  )
}
