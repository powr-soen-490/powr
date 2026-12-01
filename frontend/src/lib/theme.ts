// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useLayoutEffect, useState } from 'react'

// Light or dark, chosen in Settings. Kept in this browser until the account API stores
// preferences (#192). The dark colours are in styles/tokens.css under data-theme="dark".
// Only the signed-in app follows it: login, sign-up and Toast set-up stay light.
export type Theme = 'light' | 'dark'

const KEY = 'powr.theme'
const CHANGED = 'powr:theme-changed'

export function readTheme(): Theme {
  try {
    return localStorage.getItem(KEY) === 'dark' ? 'dark' : 'light'
  } catch {
    return 'light' // Storage blocked: the default theme, not an error.
  }
}

export function applyTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme
}

export function saveTheme(theme: Theme): void {
  try {
    localStorage.setItem(KEY, theme)
  } catch {
    // Storage blocked: the theme lasts until the page reloads.
  }
  window.dispatchEvent(new Event(CHANGED))
}

// The current theme, updated when it is changed on this page or in another tab.
export function useTheme(): Theme {
  const [theme, setTheme] = useState(readTheme)

  useEffect(() => {
    const refresh = () => setTheme(readTheme())
    window.addEventListener(CHANGED, refresh)
    window.addEventListener('storage', refresh)
    return () => {
      window.removeEventListener(CHANGED, refresh)
      window.removeEventListener('storage', refresh)
    }
  }, [])

  return theme
}

// Puts the saved theme on the page while the calling screen is shown, light again after.
// A layout effect, so a dark-theme user never sees a light flash.
export function useAppliedTheme(): void {
  const theme = useTheme()
  useLayoutEffect(() => {
    applyTheme(theme)
    return () => applyTheme('light')
  }, [theme])
}
