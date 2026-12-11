// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import {
  approveAccessRequest,
  declineAccessRequest,
  inviteOwner,
  listAccessRequests,
  resendAccessInvite,
  type AccessDecision,
  type AccessRequest,
  type AccessRequestStatus,
} from '../api/accessRequests'
import './AccessRequests.css'

const FILTERS: Array<{ label: string; value: AccessRequestStatus | 'all' }> = [
  { label: 'All', value: 'all' },
  { label: 'Pending', value: 'pending' },
  { label: 'Approved', value: 'approved' },
  { label: 'Declined', value: 'declined' },
  { label: 'Waitlist', value: 'waitlist' },
]

function requestStatus(request: AccessRequest): string {
  if (request.status === 'pending') return 'Pending review'
  if (request.status === 'declined') return 'Declined'
  if (request.status === 'waitlist') return 'Waitlist'
  if (request.invite_accepted_at) return 'Joined'
  if (request.invite_expires_at && new Date(request.invite_expires_at) < new Date()) {
    return 'Invite expired'
  }
  return 'Approved · invite sent'
}

function formatDate(value: string | null): string {
  if (!value) return '—'
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value))
}

export function AccessRequests() {
  const [requests, setRequests] = useState<AccessRequest[]>([])
  const [filter, setFilter] = useState<AccessRequestStatus | 'all'>('all')
  const [email, setEmail] = useState('')
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [busyRequestId, setBusyRequestId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<{ message: string; error: boolean } | null>(null)

  const refresh = useCallback(async () => {
    setError(null)
    try {
      setRequests(await listAccessRequests())
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not load access requests.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    async function load() {
      try {
        const loaded = await listAccessRequests()
        if (active) setRequests(loaded)
      } catch (cause) {
        if (active) {
          setError(cause instanceof Error ? cause.message : 'Could not load access requests.')
        }
      } finally {
        if (active) setLoading(false)
      }
    }
    void load()
    return () => { active = false }
  }, [])

  const visibleRequests = useMemo(
    () => filter === 'all' ? requests : requests.filter((request) => request.status === filter),
    [filter, requests],
  )

  async function submitOwnerInvite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setNotice(null)
    setSubmitting(true)
    try {
      const decision = await inviteOwner(email.trim())
      setRequests((current) => [
        decision.request,
        ...current.filter((request) => request.id !== decision.request.id),
      ])
      setEmail('')
      setNotice({
        message: decision.email_sent
          ? `Owner invitation sent to ${decision.request.email}.`
          : `The request was saved, but the invitation email to ${decision.request.email} could not be sent. Resend it from the list.`,
        error: !decision.email_sent,
      })
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not invite the owner.')
    } finally {
      setSubmitting(false)
    }
  }

  async function decide(
    id: string,
    action: (requestId: string) => Promise<AccessDecision>,
    successMessage: (decision: AccessDecision) => string,
  ) {
    setError(null)
    setNotice(null)
    setBusyRequestId(id)
    try {
      const decision = await action(id)
      setRequests((current) => current.map((request) =>
        request.id === decision.request.id ? decision.request : request,
      ))
      setNotice({ message: successMessage(decision), error: !decision.email_sent })
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not update the access request.')
    } finally {
      setBusyRequestId(null)
    }
  }

  return (
    <div className="access-requests-page">
      <header className="access-requests-header">
        <p className="access-requests-kicker">POWR team</p>
        <h1>Access requests</h1>
        <p className="subtitle">Review requests to join powr and manage owner invitations.</p>
      </header>

      <section className="card access-requests-card" aria-labelledby="owner-invite-heading">
        <h2 id="owner-invite-heading">Invite a restaurant owner</h2>
        <p>Send an owner a one-time invitation link by email.</p>
        <form className="access-owner-form" onSubmit={(event) => void submitOwnerInvite(event)}>
          <label htmlFor="access-owner-email">Email address</label>
          <div className="access-owner-controls">
            <input
              id="access-owner-email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? 'Sending…' : 'Invite owner'}
            </button>
          </div>
        </form>
      </section>

      <section className="card access-requests-card" aria-labelledby="requests-heading">
        <div className="access-requests-heading">
          <div>
            <h2 id="requests-heading">Requests</h2>
            <p>Pending requests appear first. Owner invitations and kitchen-manager requests are listed here.</p>
          </div>
          <button type="button" className="btn access-refresh" onClick={() => void refresh()}>
            Refresh
          </button>
        </div>

        <div className="access-filters" aria-label="Filter requests">
          {FILTERS.map(({ label, value }) => (
            <button
              key={value}
              type="button"
              className={`access-filter ${filter === value ? 'active' : ''}`}
              aria-pressed={filter === value}
              onClick={() => setFilter(value)}
            >
              {label}
            </button>
          ))}
        </div>

        {notice && (
          <p className={notice.error ? 'access-error' : 'access-notice'} role={notice.error ? 'alert' : 'status'}>
            {notice.message}
          </p>
        )}
        {error && <p className="access-error" role="alert">{error}</p>}

        {loading ? (
          <p className="access-muted" role="status">Loading access requests…</p>
        ) : visibleRequests.length === 0 ? (
          <p className="access-muted">No {filter === 'all' ? '' : `${filter} `}requests.</p>
        ) : (
          <ul className="access-request-list">
            {visibleRequests.map((request) => {
              const busy = busyRequestId === request.id
              const canResend = request.status === 'approved' && !request.invite_accepted_at
              return (
                <li key={request.id} className="access-request">
                  <div className="access-request-main">
                    <div className="access-request-title">
                      <strong>{request.email}</strong>
                      <span className={`access-status status-${request.status}`}>
                        {requestStatus(request)}
                      </span>
                    </div>
                    <dl className="access-request-details">
                      <div><dt>Request type</dt><dd>{request.role === 'owner' ? 'Restaurant owner' : 'Kitchen manager'}</dd></div>
                      <div><dt>Restaurant</dt><dd>{request.restaurant_name ?? 'Not created yet'}</dd></div>
                      <div><dt>Requested by</dt><dd>{request.requested_by_email ?? 'Self-request'}</dd></div>
                      <div><dt>Submitted</dt><dd>{formatDate(request.created_at)}</dd></div>
                      {request.decided_by_email && (
                        <div><dt>Decided by</dt><dd>{request.decided_by_email}</dd></div>
                      )}
                      {request.invite_expires_at && (
                        <div><dt>Invite expires</dt><dd>{formatDate(request.invite_expires_at)}</dd></div>
                      )}
                    </dl>
                  </div>
                  <div className="access-request-actions">
                    {request.status === 'pending' && (
                      <>
                        <button
                          type="button"
                          className="btn btn-primary"
                          disabled={busyRequestId !== null}
                          onClick={() => void decide(
                            request.id,
                            approveAccessRequest,
                            ({ request: decided, email_sent }) => email_sent
                              ? `Approved ${decided.email}; the invitation email was sent.`
                              : `Approved ${decided.email}, but the invitation email could not be sent.`,
                          )}
                        >
                          {busy ? 'Approving…' : 'Approve'}
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger"
                          disabled={busyRequestId !== null}
                          onClick={() => void decide(
                            request.id,
                            declineAccessRequest,
                            ({ request: decided, email_sent }) => email_sent
                              ? `Declined ${decided.email}; the decision email was sent.`
                              : `Declined ${decided.email}, but the decision email could not be sent.`,
                          )}
                        >
                          {busy ? 'Declining…' : 'Decline'}
                        </button>
                      </>
                    )}
                    {canResend && (
                      <button
                        type="button"
                        className="btn"
                        disabled={busyRequestId !== null}
                        onClick={() => void decide(
                          request.id,
                          resendAccessInvite,
                          ({ request: resent, email_sent }) => email_sent
                            ? `A new invitation link was sent to ${resent.email}.`
                            : `A new link was created, but the invitation email to ${resent.email} could not be sent.`,
                        )}
                      >
                        {busy ? 'Resending…' : 'Resend invite'}
                      </button>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </section>
    </div>
  )
}
