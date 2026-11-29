// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { Settings } from './Settings'

describe('Settings page', () => {
  afterEach(cleanup)

  it('switches the unit system between metric and imperial', () => {
    render(<Settings />)
    const unit = screen.getByLabelText<HTMLSelectElement>('Unit system')
    expect(unit.value).toBe('metric')

    fireEvent.change(unit, { target: { value: 'imperial' } })
    expect(unit.value).toBe('imperial')

    fireEvent.change(unit, { target: { value: 'metric' } })
    expect(unit.value).toBe('metric')
  })
})
