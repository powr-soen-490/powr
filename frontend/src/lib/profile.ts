// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'

// The user's first name, kept in this browser until the account API stores it (#192). One
// entry per account, so two people sharing a computer each keep their own name.
const key = (userId: string) => `powr.firstName.${userId}`
const CHANGED = 'powr:first-name-changed'

export function readFirstName(userId: string): string {
  try {
    return localStorage.getItem(key(userId)) ?? ''
  } catch {
    return '' // Storage blocked (private window, strict settings): no name, not an error.
  }
}

export function saveFirstName(userId: string, name: string): void {
  const value = name.trim()
  try {
    if (value) localStorage.setItem(key(userId), value)
    else localStorage.removeItem(key(userId))
  } catch {
    // Storage blocked: the name lasts until the page reloads.
  }
  window.dispatchEvent(new Event(CHANGED))
}

// The saved first name, updated when it is changed on this page or in another tab.
export function useFirstName(userId: string | undefined): string {
  const [name, setName] = useState(() => (userId ? readFirstName(userId) : ''))

  useEffect(() => {
    if (!userId) return
    const refresh = () => setName(readFirstName(userId))
    refresh()
    window.addEventListener(CHANGED, refresh)
    window.addEventListener('storage', refresh)
    return () => {
      window.removeEventListener(CHANGED, refresh)
      window.removeEventListener('storage', refresh)
    }
  }, [userId])

  return name
}

// "Good morning" before noon, "Good afternoon" until 6pm, "Good evening" after.
export function greeting(now: Date = new Date()): string {
  const hour = now.getHours()
  if (hour < 12) return 'Good morning'
  return hour < 18 ? 'Good afternoon' : 'Good evening'
}
