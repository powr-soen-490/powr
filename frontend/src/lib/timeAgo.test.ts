// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { describe, expect, it } from 'vitest'
import { timeAgo } from './timeAgo'

const NOW = new Date('2026-12-01T12:00:00Z')
const before = (ms: number) => new Date(NOW.getTime() - ms)

describe('timeAgo', () => {
  it.each([
    [30_000, 'just now'],
    [5 * 60_000, '5 min ago'],
    [2 * 3_600_000, '2 h ago'],
    [26 * 3_600_000, '1 day ago'],
    [3 * 86_400_000, '3 days ago'],
  ])('%i ms ago reads "%s"', (ms, text) => {
    expect(timeAgo(before(ms), NOW)).toBe(text)
  })

  it('treats a time in the future as just now', () => {
    expect(timeAgo(new Date(NOW.getTime() + 60_000), NOW)).toBe('just now')
  })
})
