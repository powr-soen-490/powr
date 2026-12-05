// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Whether an owner has been through the setup flow (pages/setup) in this browser, finished or
// skipped. Until then, signing up or logging in opens the flow before the dashboard. One entry
// per account, like the first name in lib/profile.ts.
const key = (userId: string) => `powr.setupFinished.${userId}`

export function readSetupFinished(userId: string): boolean {
  try {
    return localStorage.getItem(key(userId)) === '1'
  } catch {
    return true // Storage blocked: don't send the owner through setup on every login.
  }
}

export function markSetupFinished(userId: string): void {
  try {
    localStorage.setItem(key(userId), '1')
  } catch {
    // Storage blocked: the flow may show again at the next login.
  }
}
