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
