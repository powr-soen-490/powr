// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { act, cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { CountUp } from './CountUp'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('CountUp', () => {
  it('shows the final value at once when motion is reduced', () => {
    vi.stubGlobal('matchMedia', vi.fn().mockReturnValue({ matches: true }))
    const { container } = render(<CountUp value="$610" />)
    expect(container.querySelector('[aria-hidden="true"]')?.textContent).toBe('$610')
  })

  it('counts up to the value and gives screen readers only the final value', () => {
    vi.useFakeTimers()
    vi.stubGlobal('matchMedia', vi.fn().mockReturnValue({ matches: false }))
    const { container } = render(<CountUp value="$1,230" />)
    const shown = () => container.querySelector('[aria-hidden="true"]')?.textContent

    expect(shown()).toBe('$0')
    expect(screen.getByText('$1,230').className).toBe('visually-hidden')

    act(() => {
      vi.advanceTimersByTime(1000)
    })
    expect(shown()).toBe('$1,230')
  })

  it('counts to a new value when it changes, and ends on it', () => {
    vi.useFakeTimers()
    vi.stubGlobal('matchMedia', vi.fn().mockReturnValue({ matches: false }))
    const { container, rerender } = render(<CountUp value="$610" />)
    const shown = () => container.querySelector('[aria-hidden="true"]')?.textContent
    act(() => {
      vi.advanceTimersByTime(1000)
    })
    expect(shown()).toBe('$610')

    rerender(<CountUp value="$1,230" />)
    act(() => {
      vi.advanceTimersByTime(1000)
    })
    expect(shown()).toBe('$1,230')
  })

  it('leaves text without a number unchanged', () => {
    render(<CountUp value="—" />)
    expect(screen.getByText('—')).toBeTruthy()
  })
})
