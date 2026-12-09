// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { describe, expect, it } from 'vitest'
import { dishPlaceholder } from './dishPicture'

describe('dishPlaceholder', () => {
  it.each([
    ['BEEF AND LAMB GYRO PITA', 'Hamburger'],
    ['2 Souvlaki stick Platter', 'Flame'],
    ['GREEK VILLAGE SALAD', 'Leaf'],
    ['Beef & Lamb Pita , Fries and Soda', 'Hamburger'],
    ['BAKLAVA', 'Cake'],
    ['SPINACH PIE (SPANAKOPITA)', 'Cookie'],
    ['Large Tray Greek Salad', 'Leaf'],
  ])('shows %s as %s', (name, icon) => {
    expect(dishPlaceholder(name).icon).toBe(icon)
  })

  it('falls back to the first letter', () => {
    expect(dishPlaceholder('Moussaka')).toEqual({ icon: null, letter: 'M' })
  })
})
