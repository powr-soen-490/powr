// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { describe, expect, it } from 'vitest'
import { foodFor } from './food'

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
