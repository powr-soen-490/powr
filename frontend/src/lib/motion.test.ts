// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { afterEach, describe, expect, it, vi } from 'vitest'
import { formatNumber, prefersReducedMotion, splitNumber } from './motion'

function mockReducedMotion(reduce: boolean) {
  vi.stubGlobal('matchMedia', vi.fn().mockReturnValue({ matches: reduce }))
}

afterEach(() => {
  vi.unstubAllGlobals()
  delete (document as { startViewTransition?: unknown }).startViewTransition
})

describe('prefersReducedMotion', () => {
  it('follows the system setting', () => {
    mockReducedMotion(true)
    expect(prefersReducedMotion()).toBe(true)
    mockReducedMotion(false)
    expect(prefersReducedMotion()).toBe(false)
  })

  it('skips motion when the setting cannot be read', () => {
    vi.stubGlobal('matchMedia', undefined)
    expect(prefersReducedMotion()).toBe(true)
  })
})

describe('splitNumber and formatNumber', () => {
  it('keeps what is around the number', () => {
    expect(splitNumber('$1,230')).toEqual({ prefix: '$', value: 1230, suffix: '', decimals: 0 })
    expect(splitNumber('91')).toEqual({ prefix: '', value: 91, suffix: '', decimals: 0 })
    expect(splitNumber('4.5 kg')).toEqual({ prefix: '', value: 4.5, suffix: ' kg', decimals: 1 })
    expect(splitNumber('—')).toBeNull()
  })

  it('formats like the original value', () => {
    expect(formatNumber(1230, 0, true)).toBe('1,230')
    expect(formatNumber(4.46, 1, false)).toBe('4.5')
  })
})
