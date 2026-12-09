// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { describe, expect, it } from 'vitest'
import { RecipeApiError } from '../../api/recipes'
import { errorMessage, percent, todayIso } from './format'

describe('menu mapping text helpers', () => {
  it('shows the API message, or a generic one for anything else', () => {
    expect(errorMessage(new RecipeApiError('That ingredient is gone.', 404))).toBe(
      'That ingredient is gone.',
    )
    expect(errorMessage(new Error('boom'))).toBe('Something went wrong. Try again.')
  })

  it('turns a share into a whole percent, with a dash when there is none', () => {
    expect(percent('0.456')).toBe('46%')
    expect(percent(null)).toBe('—')
  })

  it('gives today as YYYY-MM-DD', () => {
    expect(todayIso()).toMatch(/^\d{4}-\d{2}-\d{2}$/)
  })
})
