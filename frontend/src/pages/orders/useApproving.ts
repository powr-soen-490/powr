// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useRef, useState } from 'react'
import { prefersReducedMotion } from '../../lib/motion'

// How long each order shows "Approving…" before its check mark draws.
const STEP_MS = 550

// Approves orders one after the other, in place on the page: each order shows "Approving…",
// then its status turns into a check mark, then the next one starts. With "reduce motion" they
// are all approved at once.
export function useApproving(approve: (orderId: string) => void) {
  const [queue, setQueue] = useState<string[]>([])
  // The orders approved here, so their status draws a check mark instead of just appearing.
  const [ticked, setTicked] = useState<string[]>([])
  // How many were approved by the last run, for the screen reader announcement.
  const [lastRun, setLastRun] = useState(0)
  const approveRef = useRef(approve)
  useEffect(() => {
    approveRef.current = approve
  })

  const current = queue[0] ?? null
  useEffect(() => {
    if (current === null) return
    const timer = setTimeout(() => {
      approveRef.current(current)
      setTicked((list) => [...list, current])
      setLastRun((count) => count + 1)
      setQueue((list) => list.slice(1))
    }, STEP_MS)
    return () => clearTimeout(timer)
  }, [current])

  const start = (orderIds: string[]) => {
    if (orderIds.length === 0 || queue.length > 0) return
    setLastRun(0)
    if (prefersReducedMotion()) {
      orderIds.forEach((id) => approveRef.current(id))
      setTicked((list) => [...list, ...orderIds])
      setLastRun(orderIds.length)
      return
    }
    setQueue(orderIds)
  }

  return {
    start,
    busy: queue.length > 0,
    isApproving: (orderId: string) => orderId === current,
    isTicked: (orderId: string) => ticked.includes(orderId),
    lastRun,
  }
}
