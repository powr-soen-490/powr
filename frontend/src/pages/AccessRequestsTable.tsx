// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import {
  approveAccessRequest,
  declineAccessRequest,
  resendAccessInvite,
  type AccessDecision,
  type AccessRequest,
  type AccessRequestStatus,
} from '../api/accessRequests'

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

function Detail({ label, value, wide = false }: { label: string; value: string; wide?: boolean }) {
  return (
    <div className={wide ? 'access-request-wide' : undefined}>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  )
}

// What the team needs to decide a request; an owner who asked on the landing page (#234) also
// says who they are, where the restaurant is, its POS, and optionally its website and a note.
function RequestDetails({ request }: { request: AccessRequest }) {
  return (
    <dl className="access-request-details">
      <Detail
        label="Request type"
        value={request.role === 'owner' ? 'Restaurant owner' : 'Kitchen manager'}
      />
      {request.requester_name && <Detail label="Name" value={request.requester_name} />}
      <Detail label="Restaurant" value={request.restaurant_name ?? 'Not created yet'} />
      {request.city && <Detail label="City" value={request.city} />}
      {request.pos && <Detail label="POS" value={request.pos === 'toast' ? 'Toast' : 'Other'} />}
      {/* Plain text, not a link: the visitor typed it and nobody has checked it. */}
      {request.website && <Detail label="Website" value={request.website} />}
      <Detail label="Requested by" value={request.requested_by_email ?? 'Self-request'} />
      <Detail label="Submitted" value={formatDate(request.created_at)} />
      {request.decided_by_email && <Detail label="Decided by" value={request.decided_by_email} />}
      {request.invite_expires_at && (
        <Detail label="Invite expires" value={formatDate(request.invite_expires_at)} />
      )}
      {request.note && <Detail label="Note" value={request.note} wide />}
    </dl>
  )
}

type DecideRequest = (
  id: string,
  action: (requestId: string) => Promise<AccessDecision>,
  successMessage: (decision: AccessDecision) => string,
) => void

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
  // A waitlisted owner (POS other than Toast) is decided like a pending request.
  const canDecide = request.status === 'pending' || request.status === 'waitlist'
  const canResend = request.status === 'approved' && !request.invite_accepted_at
  return (
    <li className="access-request">
      <div className="access-request-main">
        <div className="access-request-title">
          <strong>{request.email}</strong>
          <span className={`access-status status-${request.status}`}>{requestStatus(request)}</span>
        </div>
        <RequestDetails request={request} />
      </div>
      <div className="access-request-actions">
        {canDecide && (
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

export function RequestsSection({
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
            Waiting requests appear first. Owner invitations, requests from the landing page and
            kitchen-manager requests are listed here.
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
