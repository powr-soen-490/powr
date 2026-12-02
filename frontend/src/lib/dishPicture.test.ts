// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { describe, expect, it } from 'vitest'
import { dishPlaceholder } from './dishPicture'

describe('dishPlaceholder', () => {
  it.each([
    ['BEEF AND LAMB GYRO PITA', '🥙'],
    ['2 Souvlaki stick Platter', '🍢'],
    ['GREEK VILLAGE SALAD', '🥗'],
    ['Beef & Lamb Pita , Fries and Soda', '🥙'],
    ['BAKLAVA', '🍰'],
    ['SPINACH PIE (SPANAKOPITA)', '🥧'],
    ['Large Tray Greek Salad', '🥗'],
  ])('shows %s as %s', (name, picture) => {
    expect(dishPlaceholder(name)).toBe(picture)
  })

  it('falls back to the first letter', () => {
    expect(dishPlaceholder('Moussaka')).toBe('M')
  })
})
