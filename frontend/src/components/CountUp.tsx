// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import { formatNumber, prefersReducedMotion, splitNumber } from '../lib/motion'

const DURATION_MS = 700

// Shows a number counting up from 0 the first time it appears ("$610", "42", "91"), then
// stays still. Screen readers only get the final value. With reduced motion, or text that
// isn't a number, the value shows at once.
export function CountUp({ value }: { value: string }) {
  const parts = splitNumber(value)
  const animate = parts !== null && !prefersReducedMotion()
  const [shown, setShown] = useState(animate ? 0 : parts?.value ?? 0)

  useEffect(() => {
    if (!animate || parts === null) return
    const target = parts.value
    let frame = 0
    const start = performance.now()
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / DURATION_MS)
      const eased = 1 - (1 - progress) ** 3
      setShown(target * eased)
      if (progress < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
    // Only the first appearance counts up; a new value later shows directly.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  if (parts === null) return <>{value}</>
  const grouped = value.includes(',')
  const display = shown >= parts.value || !animate
    ? value
    : `${parts.prefix}${formatNumber(shown, parts.decimals, grouped)}${parts.suffix}`
  return (
    <>
      <span className="visually-hidden">{value}</span>
      <span aria-hidden="true">{display}</span>
    </>
  )
}
