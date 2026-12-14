// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  listTeamRequests,
  requestKitchenManager,
  TeamApiError,
  type TeamAccessRequest,
} from '../api/team'
import type { AuthUser } from '../api/auth'
import './Team.css'

function requestStatus(request: TeamAccessRequest): string {
  if (request.status === 'pending') return 'Waiting for powr approval'
  if (request.status === 'approved') {
    return request.invite_accepted_at ? 'Joined' : 'Approved · invite email sent'
  }
  if (request.status === 'waitlist') return 'On the waitlist'
  return 'Declined'
}

export function Team({ user }: { user: AuthUser }) {
  const [requests, setRequests] = useState<TeamAccessRequest[]>([])
  const [email, setEmail] = useState('')
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    setError(null)
    try {
      setRequests(await listTeamRequests())
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not load team requests.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    async function load() {
      try {
        const loaded = await listTeamRequests()
        if (active) setRequests(loaded)
      } catch (cause) {
        if (active) {
          setError(cause instanceof Error ? cause.message : 'Could not load team requests.')
        }
      } finally {
        if (active) setLoading(false)
      }
    }
    void load()
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    const timer = window.setInterval(() => void refresh(), 15_000)
    return () => window.clearInterval(timer)
  }, [refresh])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setNotice(null)
    setSubmitting(true)
    try {
      const request = await requestKitchenManager(email.trim())
      setRequests((current) => [request, ...current.filter((item) => item.id !== request.id)])
      setEmail('')
      setNotice('Request sent. The powr team will review it before an invite link is sent.')
    } catch (cause) {
      setError(cause instanceof TeamApiError ? cause.message : 'Could not send the request.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="team-page">
      <header className="team-header">
        <p className="team-kicker">{user.restaurant_name}</p>
        <h1>Team</h1>
        <p className="subtitle">Invite a kitchen manager to work with your restaurant.</p>
      </header>

      <section className="card team-card" aria-labelledby="team-invite-heading">
        <h2 id="team-invite-heading">Invite a kitchen manager</h2>
        <p>Powr reviews each request before an invitation is sent.</p>
        <form className="team-invite-form" onSubmit={(event) => void submit(event)}>
          <label htmlFor="team-invite-email">Email address</label>
          <div className="team-invite-controls">
            <input
              id="team-invite-email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? 'Sending…' : 'Request invite'}
            </button>
          </div>
        </form>
        {notice && (
          <p className="team-notice" role="status">
            {notice}
          </p>
        )}
        {error && (
          <p className="team-error" role="alert">
            {error}
          </p>
        )}
      </section>

      <section className="card team-card" aria-labelledby="team-requests-heading">
        <div className="team-card-heading">
          <h2 id="team-requests-heading">Kitchen-manager requests</h2>
          <button type="button" className="btn team-refresh" onClick={() => void refresh()}>
            Refresh status
          </button>
        </div>
        {loading ? (
          <p className="team-muted">Loading requests…</p>
        ) : requests.length === 0 ? (
          <p className="team-muted">No kitchen-manager requests yet.</p>
        ) : (
          <ul className="team-request-list">
            {requests.map((request) => (
              <li key={request.id} className="team-request">
                <div>
                  <strong>{request.email}</strong>
                  <span>{requestStatus(request)}</span>
                </div>
                <time dateTime={request.created_at}>
                  {new Date(request.created_at).toLocaleDateString()}
                </time>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
