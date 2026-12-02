// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { greeting, readFirstName, saveFirstName, useFirstName } from './profile'

afterEach(() => localStorage.clear())

describe('first name', () => {
  it('is saved per account and trimmed', () => {
    saveFirstName('user-1', '  Marco ')
    saveFirstName('user-2', 'John')

    expect(readFirstName('user-1')).toBe('Marco')
    expect(readFirstName('user-2')).toBe('John')
  })

  it('is removed when saved blank', () => {
    saveFirstName('user-1', 'Marco')
    saveFirstName('user-1', '   ')

    expect(readFirstName('user-1')).toBe('')
  })

  it('updates every component showing it', () => {
    const { result } = renderHook(() => useFirstName('user-1'))
    expect(result.current).toBe('')

    act(() => saveFirstName('user-1', 'Marco'))

    expect(result.current).toBe('Marco')
  })
})

describe('greeting', () => {
  it.each([
    [8, 'Good morning'],
    [11, 'Good morning'],
    [12, 'Good afternoon'],
    [17, 'Good afternoon'],
    [18, 'Good evening'],
    [23, 'Good evening'],
  ])('at %i:00 says "%s"', (hour, text) => {
    expect(greeting(new Date(2026, 11, 1, hour, 30))).toBe(text)
  })
})
