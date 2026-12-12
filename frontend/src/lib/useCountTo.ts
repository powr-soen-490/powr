// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useRef, useState } from 'react'
import { prefersReducedMotion } from './motion'

// A number that counts to `target` with an ease-out: from 0 the first time, then from the
// number on screen whenever the target changes. With reduced motion it is always the target.
// Used by CountUp and the approve-orders card.
export function useCountTo(target: number, durationMs: number): number {
  const reduce = prefersReducedMotion()
  const [shown, setShown] = useState(0)
  const from = useRef(0)
  useEffect(() => {
    if (reduce) return
    let start: number | null = null
    const begin = from.current
    let frame = 0
    const tick = (now: number) => {
      start ??= now
      const progress = Math.max(0, Math.min(1, (now - start) / durationMs))
      const value = progress === 1 ? target : begin + (target - begin) * (1 - (1 - progress) ** 3)
      from.current = value
      setShown(value)
      if (progress < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [target, reduce, durationMs])
  return reduce ? target : shown
}
