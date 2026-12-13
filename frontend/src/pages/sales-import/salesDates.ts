// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Mykonos Grill's Toast history starts in 2024 (story #52); the server uses the same default.
export const HISTORY_START = '2024-01-01'
// A business day ends after closing, often around 4am the next morning, so the newest day
// that can be imported is the one that ended 36 hours after midnight UTC (as on the server).
const BUSINESS_DAY_SETTLE_MS = 36 * 60 * 60 * 1000

export const number = new Intl.NumberFormat('en-US')

export function lastFinishedBusinessDay(now: number = Date.now()): string {
  return new Date(now - BUSINESS_DAY_SETTLE_MS).toISOString().slice(0, 10)
}

export function formatDate(iso: string): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

// "Last 30 days" ends on the newest finished business day and counts it as one of the 30.
function daysBefore(iso: string, days: number): string {
  const date = new Date(`${iso}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() - (days - 1))
  return date.toISOString().slice(0, 10)
}

export function presetsFor(latestDay: string) {
  return [
    { label: 'Last 7 days', start: daysBefore(latestDay, 7) },
    { label: 'Last 30 days', start: daysBefore(latestDay, 30) },
    { label: 'Last 90 days', start: daysBefore(latestDay, 90) },
    { label: 'All history', start: HISTORY_START },
  ]
}
