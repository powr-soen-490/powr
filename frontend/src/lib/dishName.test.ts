// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { describe, expect, it } from 'vitest'
import { readableDishName } from './dishName'

describe('readableDishName', () => {
  it('turns an all-capitals Toast name into a sentence', () => {
    expect(readableDishName('BEEF AND LAMB GYRO PITA')).toBe('Beef and lamb gyro pita')
    expect(readableDishName('  CHOICE OF 2 SOUVLAKI STICKS PLATE ')).toBe(
      'Choice of 2 souvlaki sticks plate',
    )
  })

  it('keeps a name that was typed with lowercase letters', () => {
    expect(readableDishName('Gyro Loose Meat Beef/Lamb Platter')).toBe(
      'Gyro Loose Meat Beef/Lamb Platter',
    )
    expect(readableDishName('"NEW" Combo Special for 2')).toBe('"NEW" Combo Special for 2')
  })

  it('leaves names without letters alone', () => {
    expect(readableDishName('#12')).toBe('#12')
  })
})
