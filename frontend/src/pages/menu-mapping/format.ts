// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { RecipeApiError } from '../../api/recipes'

// Text helpers shared by the Menu Mapping page and its parts.

export const errorMessage = (e: unknown) => (e instanceof RecipeApiError ? e.message : 'Something went wrong. Try again.')

export const percent = (share: string | null) => (share === null ? '—' : `${Math.round(Number(share) * 100)}%`)

export const formatDate = (iso: string) =>
  new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })

// Today in the browser's time zone, as YYYY-MM-DD for a date input's min.
export function todayIso(): string {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10)
}
