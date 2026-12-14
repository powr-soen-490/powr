// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { readDetail, send, SERVER_ERROR } from './client'

export type TeamRequestStatus = 'pending' | 'approved' | 'declined' | 'waitlist'

export interface TeamAccessRequest {
  id: string
  role: 'kitchen_manager'
  email: string
  status: TeamRequestStatus
  restaurant_id: string
  restaurant_name: string | null
  requested_by_email: string | null
  decided_by_email: string | null
  decided_at: string | null
  created_at: string
  invite_expires_at: string | null
  invite_accepted_at: string | null
}

export class TeamApiError extends Error {
  status: number

  constructor(message: string, status = 0) {
    super(message)
    this.name = 'TeamApiError'
    this.status = status
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await send(method, path, body, (message) => new TeamApiError(message))
  if (!response.ok) {
    const detail = await readDetail(response)
    throw new TeamApiError(
      response.status >= 500 || !detail ? SERVER_ERROR : detail,
      response.status,
    )
  }
  return (await response.json()) as T
}

export function listTeamRequests(): Promise<TeamAccessRequest[]> {
  return request<TeamAccessRequest[]>('GET', '/api/invites/requests')
}

export function requestKitchenManager(email: string): Promise<TeamAccessRequest> {
  return request<TeamAccessRequest>('POST', '/api/invites', { email })
}
