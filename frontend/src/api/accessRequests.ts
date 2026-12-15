// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { readDetail, send, SERVER_ERROR } from './client'

export type AccessRequestStatus = 'pending' | 'approved' | 'declined' | 'waitlist'
export type AccessRequestRole = 'owner' | 'kitchen_manager'

export interface AccessRequest {
  id: string
  role: AccessRequestRole
  email: string
  status: AccessRequestStatus
  restaurant_id: string | null
  // The kitchen manager's restaurant, or the one an owner named on the landing page
  restaurant_name: string | null
  // What an owner told us on the landing page; null for everyone else
  requester_name: string | null
  city: string | null
  pos: 'toast' | 'other' | null
  website: string | null
  note: string | null
  requested_by_email: string | null
  decided_by_email: string | null
  decided_at: string | null
  created_at: string
  invite_expires_at: string | null
  invite_accepted_at: string | null
}

export interface AccessDecision {
  request: AccessRequest
  email_sent: boolean
}

export type RestaurantOnboardingStep =
  'toast' | 'address' | 'menu' | 'vendors' | 'name' | 'complete'

export interface RestaurantOnboardingProgress {
  restaurant_id: string
  restaurant_name: string
  created_at: string
  current_step: RestaurantOnboardingStep
  step_started_at: string
  duration_is_estimated: boolean
}

export class AccessRequestsApiError extends Error {
  readonly status: number

  constructor(message: string, status = 0) {
    super(message)
    this.name = 'AccessRequestsApiError'
    this.status = status
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await send(method, path, body, (message) => new AccessRequestsApiError(message))
  if (!response.ok) {
    const detail = await readDetail(response)
    throw new AccessRequestsApiError(
      response.status >= 500 || !detail ? SERVER_ERROR : detail,
      response.status,
    )
  }
  return (await response.json()) as T
}

export function listAccessRequests(): Promise<AccessRequest[]> {
  return request<AccessRequest[]>('GET', '/api/admin/access-requests')
}

export function inviteOwner(email: string): Promise<AccessDecision> {
  return request<AccessDecision>('POST', '/api/admin/access-requests/owner-invites', { email })
}

export function approveAccessRequest(id: string): Promise<AccessDecision> {
  return request<AccessDecision>('POST', `/api/admin/access-requests/${id}/approve`)
}

export function declineAccessRequest(id: string): Promise<AccessDecision> {
  return request<AccessDecision>('POST', `/api/admin/access-requests/${id}/decline`)
}

export function resendAccessInvite(id: string): Promise<AccessDecision> {
  return request<AccessDecision>('POST', `/api/admin/access-requests/${id}/resend`)
}

export function listRestaurantOnboardingProgress(): Promise<RestaurantOnboardingProgress[]> {
  return request<RestaurantOnboardingProgress[]>('GET', '/api/admin/onboarding-progress')
}

// A request for access sent from the landing page (U-S #20, #231).
export interface AccessRequestForm {
  name: string
  email: string
  restaurant_name: string
  city: string
  pos: 'toast' | 'other'
  website: string | null
  note: string | null
  // The hidden honeypot field, sent as typed: people never see it, so only bots fill it in and
  // the server drops those requests.
  company_fax: string
}

// Sends the request (#234). The server answers 202 whether or not it saved it, so a known email
// looks like any other; anything else throws, and the form thanks the visitor all the same.
export async function submitAccessRequest(form: AccessRequestForm): Promise<void> {
  const response = await send('POST', '/api/access-requests', form, (message) => {
    return new AccessRequestsApiError(message)
  })
  if (!response.ok) {
    throw new AccessRequestsApiError(SERVER_ERROR, response.status)
  }
}
