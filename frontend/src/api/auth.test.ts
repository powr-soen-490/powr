// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { afterEach, describe, expect, it, vi } from 'vitest'
import { AuthError, login, logout, signup } from './auth'

const REQUEST = {
  firstName: 'John',
  lastName: 'Doe',
  email: 'john@example.com',
  password: 'Str0ng!Password',
  eulaAccepted: true,
  eulaVersion: '1.1',
}

function answer(response: Response) {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response))
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('signup', () => {
  it('sends the names and no restaurant, and returns a user without a restaurant', async () => {
    const user = { user_id: 'u-1', email: 'john@example.com', restaurant_id: null, role: null }
    answer(Response.json(user, { status: 201 }))

    await expect(signup(REQUEST)).resolves.toEqual(user)

    const [, init] = vi.mocked(fetch).mock.calls[0]
    expect(JSON.parse(String(init?.body))).toEqual({
      first_name: 'John',
      last_name: 'Doe',
      email: 'john@example.com',
      password: 'Str0ng!Password',
      eula_accepted: true,
      eula_version: '1.1',
    })
  })

  it('shows the server message for a rule the form broke', async () => {
    answer(Response.json({ detail: 'Password must be at least 8 characters.' }, { status: 400 }))
    await expect(signup(REQUEST)).rejects.toThrow('Password must be at least 8 characters.')
  })

  it('never says whether the email is taken', async () => {
    answer(new Response(null, { status: 409 }))
    await expect(signup(REQUEST)).rejects.toThrow("We couldn't create an account")
  })

  it.each([422, 500])('answers %i with a generic message', async (status) => {
    answer(new Response(null, { status }))
    await expect(signup(REQUEST)).rejects.toBeInstanceOf(AuthError)
  })
})

describe('login', () => {
  it.each([
    [401, 'Email or password is incorrect'],
    [429, 'Too many failed attempts'],
    [500, 'Something went wrong'],
  ])('maps %i to a message for the user', async (status, message) => {
    answer(new Response(null, { status }))
    await expect(login('john@example.com', 'x')).rejects.toThrow(message)
  })
})

describe('logout', () => {
  it('fails when the server does', async () => {
    answer(new Response(null, { status: 500 }))
    await expect(logout()).rejects.toBeInstanceOf(AuthError)
  })
})
