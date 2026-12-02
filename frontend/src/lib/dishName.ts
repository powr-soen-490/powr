// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Toast often stores dish names in capitals ("BEEF AND LAMB GYRO PITA"). Shown as they are,
// they shout, so an all-capitals name reads as a sentence: "Beef and lamb gyro pita". Names
// with any lowercase letter were typed on purpose and stay exactly as they are.
export function readableDishName(name: string): string {
  const trimmed = name.trim()
  const hasLetters = /[A-Za-z]/.test(trimmed)
  if (!hasLetters || trimmed !== trimmed.toUpperCase()) return trimmed
  const lower = trimmed.toLowerCase()
  return lower.charAt(0).toUpperCase() + lower.slice(1)
}
