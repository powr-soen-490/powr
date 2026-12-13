// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { AuthError, signup, type AuthUser } from '../api/auth'
import { EULA_VERSION } from '../lib/eula'
import { Signup } from './Signup'

vi.mock('../api/auth', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../api/auth')>()),
  signup: vi.fn(),
}))

function renderSignup(onSignedUp = vi.fn()) {
  return render(
    <MemoryRouter>
      <Signup onSignedUp={onSignedUp} />
    </MemoryRouter>,
  )
}

function fillForm() {
  fireEvent.change(screen.getByLabelText('First name'), { target: { value: '  John ' } })
  fireEvent.change(screen.getByLabelText('Last name'), { target: { value: ' Doe' } })
  fireEvent.change(screen.getByLabelText('Work email'), { target: { value: 'owner@mykonos.com' } })
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'Abcdefg1!' } })
  fireEvent.click(screen.getByRole('checkbox'))
}

const submit = () => fireEvent.click(screen.getByRole('button', { name: 'Create account' }))

// jsdom has no modal dialogs, so stub them for this file only and put the originals back after.
const { showModal, close } = HTMLDialogElement.prototype

beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) {
    this.open = true
  }
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) {
    this.open = false
  }
})

afterAll(() => {
  HTMLDialogElement.prototype.showModal = showModal
  HTMLDialogElement.prototype.close = close
})

afterEach(() => {
  cleanup()
  vi.mocked(signup).mockReset()
})

describe('Sign-up page', () => {
  it('shows the set-up steps with the first one current', () => {
    renderSignup()

    const steps = within(screen.getByRole('list', { name: 'Set-up steps' })).getAllByRole(
      'listitem',
    )
    expect(steps.map((step) => step.querySelector('strong')?.textContent)).toEqual([
      'Create your account',
      'Add your restaurant',
      'Connect Toast',
      'Add your address',
      'Add a vendor',
    ])
    expect(steps[0].getAttribute('aria-current')).toBe('step')
    expect(within(steps[0]).getByText('You are here · about 1 minute')).toBeTruthy()
  })

  it('ticks each password rule as it is met', () => {
    renderSignup()
    const rules = () =>
      within(screen.getByRole('list', { name: 'Requirements' })).getAllByRole('listitem')
    const met = () =>
      rules()
        .filter((rule) => rule.classList.contains('met'))
        .map((rule) => rule.firstChild?.nextSibling?.textContent)

    expect(met()).toEqual([])

    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'Abcdefg1' } })
    expect(met()).toEqual(['8+ characters', 'Upper and lower case', 'A number'])

    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'Abcdefg1!' } })
    expect(met()).toHaveLength(4)
  })

  it('shows every error on an empty submit, focuses the first field and clears an error once it is fixed', () => {
    renderSignup()

    submit()

    expect(screen.getByText('Enter your first name.')).toBeTruthy()
    expect(screen.getByText('Enter your last name.')).toBeTruthy()
    expect(screen.getByText('Enter your email address.')).toBeTruthy()
    expect(screen.getByText('Enter a password.')).toBeTruthy()
    expect(screen.getByText('Agree to the End User License Agreement to continue.')).toBeTruthy()
    expect(document.activeElement).toBe(screen.getByLabelText('First name'))
    expect(signup).not.toHaveBeenCalled()

    fireEvent.change(screen.getByLabelText('First name'), { target: { value: 'John' } })
    expect(screen.queryByText('Enter your first name.')).toBeNull()
    expect(screen.getByText('Enter your last name.')).toBeTruthy()

    fireEvent.click(screen.getByRole('checkbox'))
    expect(screen.queryByText('Agree to the End User License Agreement to continue.')).toBeNull()
  })

  it('checks the email and password when the field is left', () => {
    renderSignup()

    fireEvent.change(screen.getByLabelText('Work email'), { target: { value: 'not-an-email' } })
    fireEvent.blur(screen.getByLabelText('Work email'))
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'short' } })
    fireEvent.blur(screen.getByLabelText('Password'))

    expect(screen.getByText('Enter a valid email address.')).toBeTruthy()
    expect(screen.getByText('Use at least 8 characters.')).toBeTruthy()
  })

  it('ticks or unticks the box from the agreement dialog', () => {
    renderSignup()
    const checkbox = screen.getByRole('checkbox') as HTMLInputElement

    fireEvent.click(screen.getByRole('button', { name: 'End User License Agreement' }))
    fireEvent.click(screen.getByRole('button', { name: 'Accept' }))
    expect(checkbox.checked).toBe(true)

    fireEvent.click(screen.getByRole('button', { name: 'End User License Agreement' }))
    fireEvent.click(screen.getByRole('button', { name: 'Decline' }))
    expect(checkbox.checked).toBe(false)
  })

  it('asks for no restaurant name: the restaurant is added after sign-up', () => {
    renderSignup()

    expect(screen.queryByLabelText('Restaurant name')).toBeNull()
  })

  it('signs up with the trimmed values and the current EULA version', async () => {
    const user = {
      user_id: 'u-1',
      email: 'owner@mykonos.com',
      restaurant_id: null,
      role: null,
    } as AuthUser
    vi.mocked(signup).mockResolvedValue(user)
    const onSignedUp = vi.fn()
    renderSignup(onSignedUp)

    fillForm()
    submit()

    await waitFor(() => expect(onSignedUp).toHaveBeenCalledWith(user))
    expect(signup).toHaveBeenCalledWith({
      firstName: 'John',
      lastName: 'Doe',
      email: 'owner@mykonos.com',
      password: 'Abcdefg1!',
      eulaAccepted: true,
      eulaVersion: EULA_VERSION,
    })
  })

  it('shows the server error when sign-up fails', async () => {
    vi.mocked(signup).mockRejectedValue(new AuthError('An account with this email already exists.'))
    renderSignup()

    fillForm()
    submit()

    expect(await screen.findByText('An account with this email already exists.')).toBeTruthy()
    expect(screen.getByText('Could not create account')).toBeTruthy()
    expect(document.activeElement).toBe(screen.getByLabelText('First name'))
  })
})
