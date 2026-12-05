// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Signup } from './Signup'

function renderSignup() {
  return render(
    <MemoryRouter>
      <Signup onSignedUp={vi.fn()} />
    </MemoryRouter>,
  )
}

afterEach(cleanup)

describe('Sign-up page', () => {
  it('shows the set-up steps with the first one current', () => {
    renderSignup()

    const steps = within(screen.getByRole('list', { name: 'Set-up steps' })).getAllByRole('listitem')
    expect(steps.map((step) => step.querySelector('strong')?.textContent)).toEqual([
      'Create your account',
      'Tell us your name',
      'Connect Toast',
      'Add your address',
      'Add a vendor',
    ])
    expect(steps[0].getAttribute('aria-current')).toBe('step')
    expect(within(steps[0]).getByText('You are here · about 1 minute')).toBeTruthy()
  })

  it('ticks each password rule as it is met', () => {
    renderSignup()
    const rules = () => within(screen.getByRole('list', { name: 'Requirements' })).getAllByRole('listitem')
    const met = () => rules().filter((rule) => rule.classList.contains('met')).map((rule) => rule.firstChild?.nextSibling?.textContent)

    expect(met()).toEqual([])

    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'Abcdefg1' } })
    expect(met()).toEqual(['8+ characters', 'Upper and lower case', 'A number'])

    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'Abcdefg1!' } })
    expect(met()).toHaveLength(4)
  })
})
