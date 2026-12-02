// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { describe, expect, it } from 'vitest'
import { foodFor, inCatalog } from './food'

describe('foodFor', () => {
  it('finds a picture and kind from the ingredient name', () => {
    expect(foodFor('Chicken thigh, boneless')).toEqual({ picture: '🍗', kind: 'meat' })
    expect(foodFor('Feta, block')).toEqual({ picture: '🧀', kind: 'dairy' })
    expect(foodFor('Red onion')).toEqual({ picture: '🧅', kind: 'produce' })
  })

  it('falls back to the first letter for an unknown ingredient', () => {
    expect(foodFor('saffron')).toEqual({ picture: 'S', kind: 'pantry' })
  })
})

describe('picture catalog', () => {
  it.each([
    ['Tomatoes', '🍅'],
    ['Eggplant', '🍆'],
    ['Eggs', '🥚'],
    ['Extra virgin olive oil', '🫒'],
    ['Canola oil', '🫗'],
    ['Black pepper', '🧂'],
    ['Green bell pepper', '🫑'],
    ['Grape leaves', '🍃'],
    ['Phyllo dough', '🌾'],
  ])('has a picture for %s', (name, picture) => {
    expect(foodFor(name).picture).toBe(picture)
    expect(inCatalog(name)).toBe(true)
  })

  it('says when nothing matches, so the letter placeholder shows', () => {
    expect(inCatalog('Saffron')).toBe(false)
    expect(foodFor('Saffron').picture).toBe('S')
  })
})
