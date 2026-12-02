// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { describe, expect, it } from 'vitest'
import { initials } from './initials'

describe('initials', () => {
  it('takes the first letter of the first two words', () => {
    expect(initials('Mykonos Grill')).toBe('MG')
    expect(initials('  the greek  corner taverna ')).toBe('TG')
  })

  it('uses one letter for a single word', () => {
    expect(initials('john@example.com')).toBe('J')
  })

  it('returns nothing for a blank name', () => {
    expect(initials('   ')).toBe('')
  })
})
