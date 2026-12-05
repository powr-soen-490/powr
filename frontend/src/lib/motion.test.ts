// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { afterEach, describe, expect, it, vi } from 'vitest'
import { formatNumber, prefersReducedMotion, splitNumber, withViewTransition } from './motion'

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

describe('withViewTransition', () => {
  it('runs the update inside a view transition when the browser supports it', () => {
    mockReducedMotion(false)
    const start = vi.fn((callback: () => void) => callback())
    Object.assign(document, { startViewTransition: start })
    const update = vi.fn()

    withViewTransition(update)

    expect(start).toHaveBeenCalledOnce()
    expect(update).toHaveBeenCalledOnce()
  })

  it('updates straight away without the API or with reduced motion', () => {
    mockReducedMotion(false)
    const update = vi.fn()
    withViewTransition(update)
    expect(update).toHaveBeenCalledOnce()

    mockReducedMotion(true)
    const start = vi.fn()
    Object.assign(document, { startViewTransition: start })
    withViewTransition(update)
    expect(start).not.toHaveBeenCalled()
    expect(update).toHaveBeenCalledTimes(2)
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
