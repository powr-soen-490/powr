// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import {
  approveAccessRequest,
  declineAccessRequest,
  inviteOwner,
  listAccessRequests,
  listRestaurantOnboardingProgress,
  resendAccessInvite,
  type AccessDecision,
  type AccessRequest,
  type AccessRequestStatus,
  type RestaurantOnboardingProgress,
  type RestaurantOnboardingStep,
} from '../api/accessRequests'
import './AccessRequests.css'

const FILTERS: Array<{ label: string; value: AccessRequestStatus | 'all' }> = [
  { label: 'All', value: 'all' },
  { label: 'Pending', value: 'pending' },
  { label: 'Approved', value: 'approved' },
  { label: 'Declined', value: 'declined' },
  { label: 'Waitlist', value: 'waitlist' },
]

const ONBOARDING_STEP_LABELS: Record<RestaurantOnboardingStep, string> = {
  toast: 'Connect Toast',
  address: 'Add delivery address',
  menu: 'Map the menu',
  vendors: 'Add a vendor',
  name: 'Add owner name',
  complete: 'Setup complete',
}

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

function elapsedSince(value: string, now: number): string {
  const totalMinutes = Math.max(0, Math.floor((now - new Date(value).getTime()) / 60_000))
  const days = Math.floor(totalMinutes / 1440)
  const hours = Math.floor((totalMinutes % 1440) / 60)
  const minutes = totalMinutes % 60
  if (days > 0) return `${days}d ${hours}h`
  if (hours > 0) return `${hours}h ${minutes}m`
  if (totalMinutes > 0) return `${minutes}m`
  return 'under a minute'
}

function formatDate(value: string | null): string {
  if (!value) return '—'
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value))
}

type DecideRequest = (
  id: string,
  action: (requestId: string) => Promise<AccessDecision>,
  successMessage: (decision: AccessDecision) => string,
) => void

function OwnerInviteSection({
  email,
  onEmailChange,
  submitting,
  onSubmit,
}: {
  email: string
  onEmailChange: (email: string) => void
  submitting: boolean
  onSubmit: (event: FormEvent<HTMLFormElement>) => void
}) {
  return (
    <section className="card access-requests-card" aria-labelledby="owner-invite-heading">
      <h2 id="owner-invite-heading">Invite a restaurant owner</h2>
      <p>Send an owner a one-time invitation link by email.</p>
      <form className="access-owner-form" onSubmit={(event) => onSubmit(event)}>
        <label htmlFor="access-owner-email">Email address</label>
        <div className="access-owner-controls">
          <input
            id="access-owner-email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => onEmailChange(event.target.value)}
          />
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? 'Sending…' : 'Invite owner'}
          </button>
        </div>
      </form>
    </section>
  )
}

function AccessRequestRow({
  request,
  busyRequestId,
  onDecide,
}: {
  request: AccessRequest
  busyRequestId: string | null
  onDecide: DecideRequest
}) {
  const busy = busyRequestId === request.id
  const canResend = request.status === 'approved' && !request.invite_accepted_at
  return (
    <li className="access-request">
      <div className="access-request-main">
        <div className="access-request-title">
          <strong>{request.email}</strong>
          <span className={`access-status status-${request.status}`}>{requestStatus(request)}</span>
        </div>
        <dl className="access-request-details">
          <div>
            <dt>Request type</dt>
            <dd>{request.role === 'owner' ? 'Restaurant owner' : 'Kitchen manager'}</dd>
          </div>
          <div>
            <dt>Restaurant</dt>
            <dd>{request.restaurant_name ?? 'Not created yet'}</dd>
          </div>
          <div>
            <dt>Requested by</dt>
            <dd>{request.requested_by_email ?? 'Self-request'}</dd>
          </div>
          <div>
            <dt>Submitted</dt>
            <dd>{formatDate(request.created_at)}</dd>
          </div>
          {request.decided_by_email && (
            <div>
              <dt>Decided by</dt>
              <dd>{request.decided_by_email}</dd>
            </div>
          )}
          {request.invite_expires_at && (
            <div>
              <dt>Invite expires</dt>
              <dd>{formatDate(request.invite_expires_at)}</dd>
            </div>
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
              onClick={() =>
                onDecide(request.id, approveAccessRequest, ({ request: decided, email_sent }) =>
                  email_sent
                    ? `Approved ${decided.email}; the invitation email was sent.`
                    : `Approved ${decided.email}, but the invitation email could not be sent.`,
                )
              }
            >
              {busy ? 'Approving…' : 'Approve'}
            </button>
            <button
              type="button"
              className="btn btn-danger"
              disabled={busyRequestId !== null}
              onClick={() =>
                onDecide(request.id, declineAccessRequest, ({ request: decided, email_sent }) =>
                  email_sent
                    ? `Declined ${decided.email}; the decision email was sent.`
                    : `Declined ${decided.email}, but the decision email could not be sent.`,
                )
              }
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
            onClick={() =>
              onDecide(request.id, resendAccessInvite, ({ request: resent, email_sent }) =>
                email_sent
                  ? `A new invitation link was sent to ${resent.email}.`
                  : `A new link was created, but the invitation email to ${resent.email} could not be sent.`,
              )
            }
          >
            {busy ? 'Resending…' : 'Resend invite'}
          </button>
        )}
      </div>
    </li>
  )
}

function RequestsSection({
  filter,
  onFilterChange,
  requests,
  loading,
  busyRequestId,
  error,
  notice,
  onRefresh,
  onDecide,
}: {
  filter: AccessRequestStatus | 'all'
  onFilterChange: (filter: AccessRequestStatus | 'all') => void
  requests: AccessRequest[]
  loading: boolean
  busyRequestId: string | null
  error: string | null
  notice: { message: string; error: boolean } | null
  onRefresh: () => void
  onDecide: DecideRequest
}) {
  return (
    <section className="card access-requests-card" aria-labelledby="requests-heading">
      <div className="access-requests-heading">
        <div>
          <h2 id="requests-heading">Requests</h2>
          <p>
            Pending requests appear first. Owner invitations and kitchen-manager requests are listed
            here.
          </p>
        </div>
        <button type="button" className="btn access-refresh" onClick={onRefresh}>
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
            onClick={() => onFilterChange(value)}
          >
            {label}
          </button>
        ))}
      </div>
      {notice && (
        <p
          className={notice.error ? 'access-error' : 'access-notice'}
          role={notice.error ? 'alert' : 'status'}
        >
          {notice.message}
        </p>
      )}
      {error && (
        <p className="access-error" role="alert">
          {error}
        </p>
      )}
      {loading ? (
        <p className="access-muted" role="status">
          Loading access requests…
        </p>
      ) : requests.length === 0 ? (
        <p className="access-muted">No {filter === 'all' ? '' : `${filter} `}requests.</p>
      ) : (
        <ul className="access-request-list">
          {requests.map((request) => (
            <AccessRequestRow
              key={request.id}
              request={request}
              busyRequestId={busyRequestId}
              onDecide={onDecide}
            />
          ))}
        </ul>
      )}
    </section>
  )
}

function OnboardingSection({
  onboarding,
  loading,
  error,
  now,
  onRefresh,
}: {
  onboarding: RestaurantOnboardingProgress[]
  loading: boolean
  error: string | null
  now: number
  onRefresh: () => void
}) {
  return (
    <section className="card access-requests-card" aria-labelledby="onboarding-heading">
      <div className="access-requests-heading">
        <div>
          <h2 id="onboarding-heading">Restaurant onboarding</h2>
          <p>Current setup step and time tracked at that step.</p>
        </div>
        <button type="button" className="btn access-refresh" onClick={onRefresh}>
          Refresh progress
        </button>
      </div>
      {error && (
        <p className="access-error" role="alert">
          {error}
        </p>
      )}
      {loading ? (
        <p className="access-muted" role="status">
          Loading restaurant progress…
        </p>
      ) : onboarding.length === 0 ? (
        <p className="access-muted">No active restaurants yet.</p>
      ) : (
        <ul className="access-request-list">
          {onboarding.map((restaurant) => (
            <li key={restaurant.restaurant_id} className="access-request">
              <div className="access-request-main">
                <div className="access-request-title">
                  <strong>{restaurant.restaurant_name}</strong>
                  <span
                    className={`access-status ${restaurant.current_step === 'complete' ? 'status-approved' : 'status-pending'}`}
                  >
                    {ONBOARDING_STEP_LABELS[restaurant.current_step]}
                  </span>
                </div>
                <div className="access-onboarding-time">
                  {restaurant.duration_is_estimated ? (
                    <span>
                      Exact time at this step wasn’t tracked before{' '}
                      {formatDate(restaurant.step_started_at)}. Tracking starts from that date.
                    </span>
                  ) : (
                    <span>
                      At this step for{' '}
                      <strong>{elapsedSince(restaurant.step_started_at, now)}</strong>
                      {' · '}since {formatDate(restaurant.step_started_at)}
                    </span>
                  )}
                </div>
              </div>
              <span className="access-muted">Created {formatDate(restaurant.created_at)}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function OnboardingProgress() {
  const [onboarding, setOnboarding] = useState<RestaurantOnboardingProgress[]>([])
  const [loading, setLoading] = useState(true)
  const [now, setNow] = useState(0)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    setError(null)
    try {
      setOnboarding(await listRestaurantOnboardingProgress())
      setNow(Date.now())
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : 'Could not load restaurant onboarding progress.',
      )
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    async function load() {
      try {
        const loaded = await listRestaurantOnboardingProgress()
        if (active) {
          setNow(Date.now())
          setOnboarding(loaded)
        }
      } catch (cause) {
        if (active) {
          setError(
            cause instanceof Error
              ? cause.message
              : 'Could not load restaurant onboarding progress.',
          )
        }
      } finally {
        if (active) setLoading(false)
      }
    }
    void load()
    const timer = window.setInterval(() => {
      if (active) {
        setNow(Date.now())
        void refresh()
      }
    }, 60_000)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [refresh])

  return (
    <OnboardingSection
      onboarding={onboarding}
      loading={loading}
      error={error}
      now={now}
      onRefresh={() => void refresh()}
    />
  )
}

function useOwnerInvite({
  onStart,
  onDecision,
  onError,
}: {
  onStart: () => void
  onDecision: (decision: AccessDecision) => void
  onError: (message: string) => void
}) {
  const [email, setEmail] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onStart()
    setSubmitting(true)
    try {
      const decision = await inviteOwner(email.trim())
      setEmail('')
      onDecision(decision)
    } catch (cause) {
      onError(cause instanceof Error ? cause.message : 'Could not invite the owner.')
    } finally {
      setSubmitting(false)
    }
  }

  return { email, setEmail, submitting, submit }
}

export function AccessRequests() {
  const [requests, setRequests] = useState<AccessRequest[]>([])
  const [filter, setFilter] = useState<AccessRequestStatus | 'all'>('all')
  const [loading, setLoading] = useState(true)
  const [busyRequestId, setBusyRequestId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<{ message: string; error: boolean } | null>(null)
  const {
    email,
    setEmail,
    submitting,
    submit: submitOwnerInvite,
  } = useOwnerInvite({
    onStart: () => {
      setError(null)
      setNotice(null)
    },
    onDecision: (decision) => {
      setRequests((current) => [
        decision.request,
        ...current.filter((request) => request.id !== decision.request.id),
      ])
      setNotice({
        message: decision.email_sent
          ? `Owner invitation sent to ${decision.request.email}.`
          : `The request was saved, but the invitation email to ${decision.request.email} could not be sent. Resend it from the list.`,
        error: !decision.email_sent,
      })
    },
    onError: (message) => setError(message),
  })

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
    return () => {
      active = false
    }
  }, [])

  const visibleRequests = useMemo(
    () => (filter === 'all' ? requests : requests.filter((request) => request.status === filter)),
    [filter, requests],
  )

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
      setRequests((current) =>
        current.map((request) => (request.id === decision.request.id ? decision.request : request)),
      )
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
      <OwnerInviteSection
        email={email}
        onEmailChange={setEmail}
        submitting={submitting}
        onSubmit={submitOwnerInvite}
      />
      <RequestsSection
        filter={filter}
        onFilterChange={setFilter}
        requests={visibleRequests}
        loading={loading}
        busyRequestId={busyRequestId}
        error={error}
        notice={notice}
        onRefresh={() => void refresh()}
        onDecide={(id, action, message) => void decide(id, action, message)}
      />
      <OnboardingProgress />
    </div>
  )
}
