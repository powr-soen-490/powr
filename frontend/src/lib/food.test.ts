// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { describe, expect, it } from 'vitest'
import { foodFor, inCatalog } from './food'

describe('foodFor', () => {
  it('finds an icon and kind from the ingredient name', () => {
    expect(foodFor('Chicken thigh, boneless')).toEqual({ icon: 'Bird', letter: 'C', kind: 'meat' })
    expect(foodFor('Feta, block')).toEqual({ icon: 'Cheese', letter: 'F', kind: 'dairy' })
    expect(foodFor('Red onion')).toEqual({ icon: 'Plant', letter: 'R', kind: 'produce' })
  })

  it('falls back to the first letter for an unknown ingredient', () => {
    expect(foodFor('saffron')).toEqual({ icon: null, letter: 'S', kind: 'pantry' })
  })
})

describe('icon catalog', () => {
  it.each([
    ['Tomatoes', 'Cherries'],
    ['Eggplant', 'Plant'],
    ['Eggs', 'Egg'],
    ['Extra virgin olive oil', 'Drop'],
    ['Canola oil', 'Drop'],
    ['Black pepper', 'JarLabel'],
    ['Green bell pepper', 'Pepper'],
    ['Grape leaves', 'Leaf'],
    ['Phyllo dough', 'Grains'],
  ])('has an icon for %s', (name, icon) => {
    expect(foodFor(name).icon).toBe(icon)
    expect(inCatalog(name)).toBe(true)
  })

  it('says when nothing matches, so the letter placeholder shows', () => {
    expect(inCatalog('Saffron')).toBe(false)
    expect(foodFor('Saffron').icon).toBeNull()
  })
})
