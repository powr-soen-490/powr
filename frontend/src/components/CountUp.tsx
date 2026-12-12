// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { formatNumber, prefersReducedMotion, splitNumber } from '../lib/motion'
import { useCountTo } from '../lib/useCountTo'

const DURATION_MS = 700

// Shows a number counting up from 0 the first time it appears ("$610", "42", "91"). When the
// value changes later, it counts from the old number to the new one, and always ends on the
// exact text given. Screen readers only get the final value. With reduced motion, or text that
// isn't a number, the value shows at once.
export function CountUp({ value }: { value: string }) {
  const parts = splitNumber(value)
  const animate = parts !== null && !prefersReducedMotion()
  const shown = useCountTo(parts?.value ?? 0, DURATION_MS)

  if (parts === null) return <>{value}</>
  const grouped = value.includes(',')
  // While counting, the number on its way; once there, the exact text given.
  const display =
    !animate || shown === parts.value
      ? value
      : `${parts.prefix}${formatNumber(shown, parts.decimals, grouped)}${parts.suffix}`
  return (
    <>
      <span className="visually-hidden">{value}</span>
      <span aria-hidden="true">{display}</span>
    </>
  )
}
