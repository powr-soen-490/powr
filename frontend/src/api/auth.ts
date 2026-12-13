// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { readDetail, send, SERVER_ERROR } from './client'

// The signed-in user, as returned by login and sign-up. The restaurant fields are null while the
// user has no current restaurant: a new account has none until a restaurant is added.
export interface AuthUser {
  user_id: string
  restaurant_id: string | null
  restaurant_name?: string | null
  email: string
  role: string | null
  is_platform_admin?: boolean
  first_name?: string | null
  last_name?: string | null
}

export interface SignupRequest {
  firstName: string
  lastName: string
  email: string
  password: string
  eulaAccepted: boolean
  eulaVersion: string
}

export class AuthError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'AuthError'
  }
}

const authError = (message: string) => new AuthError(message)

export class InvalidResetLinkError extends AuthError {}

function postJson(path: string, body: unknown): Promise<Response> {
  return send('POST', path, body, authError)
}

export async function requestPasswordReset(email: string): Promise<string> {
  const response = await postJson('/api/auth/forgot-password', { email })
  if (response.ok) {
    const { message } = (await response.json()) as { message: string }
    return message
  }
  if (response.status === 422) {
    throw new AuthError('Enter a valid email address.')
  }
  throw new AuthError(SERVER_ERROR)
}

export async function resetPassword(token: string, password: string): Promise<void> {
  const response = await postJson('/api/auth/reset-password', { token, password })
  if (response.ok) return
  if (response.status === 400) {
    throw new InvalidResetLinkError('This reset link is invalid or has expired.')
  }
  if (response.status === 422 || response.status === 429) {
    throw new AuthError((await readDetail(response)) ?? 'Check the form and try again.')
  }
  throw new AuthError(SERVER_ERROR)
}

// Log in with email and password, then the backend sets the session cookie after successful authentication.
export async function login(email: string, password: string): Promise<AuthUser> {
  const response = await postJson('/api/auth/login', { email, password })
  if (response.ok) {
    return (await response.json()) as AuthUser
  }
  if (response.status === 401 || response.status === 422) {
    throw new AuthError('Email or password is incorrect. Try again.')
  }
  if (response.status === 429) {
    throw new AuthError('Too many failed attempts. Wait a few minutes and try again.')
  }
  throw new AuthError(SERVER_ERROR)
}

// Restore the signed-in user from the session cookie; null when there is no valid session.
export async function fetchCurrentUser(): Promise<AuthUser | null> {
  try {
    const response = await send('GET', '/api/auth/me', undefined, authError)
    return response.ok ? ((await response.json()) as AuthUser) : null
  } catch {
    return null
  }
}

// Create the user's account (no restaurant yet), then the backend signs the new user in.
export async function signup(request: SignupRequest): Promise<AuthUser> {
  const response = await postJson('/api/auth/signup', {
    first_name: request.firstName,
    last_name: request.lastName,
    email: request.email,
    password: request.password,
    eula_accepted: request.eulaAccepted,
    eula_version: request.eulaVersion,
  })
  if (response.ok) {
    return (await response.json()) as AuthUser
  }
  if (response.status === 400) {
    // Password-policy and EULA messages are written for the user.
    throw new AuthError((await readDetail(response)) ?? 'Check the form and try again.')
  }
  if (response.status === 409) {
    // The backend deliberately doesn't say whether the email is taken.
    throw new AuthError(
      "We couldn't create an account with these details. If you already have one, log in instead.",
    )
  }
  if (response.status === 422) {
    throw new AuthError('Check the form and try again.')
  }
  throw new AuthError(SERVER_ERROR)
}

// Makes one of the user's restaurants the session's current one; returns the user with it.
export async function setCurrentRestaurant(restaurantId: string): Promise<AuthUser> {
  const response = await send(
    'PUT',
    '/api/auth/current-restaurant',
    { restaurant_id: restaurantId },
    authError,
  )
  if (response.ok) {
    return (await response.json()) as AuthUser
  }
  throw new AuthError(SERVER_ERROR)
}

// Ends the session on the server and clears the cookie.
export async function logout(): Promise<void> {
  const response = await send('POST', '/api/auth/logout', undefined, authError)
  if (!response.ok) {
    throw new AuthError(SERVER_ERROR)
  }
}
