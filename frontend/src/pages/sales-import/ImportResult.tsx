// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { ReactNode } from 'react'
import { CalendarBlank, CheckCircle, ForkKnife, Receipt } from '@phosphor-icons/react'
import type { SalesImportJob } from '../../api/pos'
import { SyncStatus } from '../../components/SyncStatus'
import { formatDate, number } from './salesDates'

// Progress of a running import, or how far a failed one got.
export function ImportProgress({ job }: { job: SalesImportJob }) {
  return (
    <section className="card si-card si-progress" aria-label="Import progress">
      <div className="si-progress-head">
        <h2>Importing orders</h2>
        <span className="si-percent">{job.percent}%</span>
      </div>
      <SyncStatus
        text={`${number.format(job.orders_imported)} orders imported · ${job.percent}% done`}
        progress={job.percent}
      />
      {job.status === 'running' && (
        <p className="label">
          Day {number.format(job.days_completed)} of {number.format(job.total_days)}. Keep this page
          open until the import finishes.
        </p>
      )}
    </section>
  )
}

function Stat({
  icon,
  label,
  value,
  detail,
}: {
  icon: ReactNode
  label: string
  value: string
  detail?: string
}) {
  return (
    <div className="card si-stat">
      <span className="si-stat-icon" aria-hidden="true">
        {icon}
      </span>
      <span className="label">{label}</span>
      <strong>{value}</strong>
      {detail && <span className="label">{detail}</span>}
    </div>
  )
}

// What a finished import brought in.
export function ImportSummary({ job }: { job: SalesImportJob }) {
  const span = `${formatDate(job.start_date)} – ${formatDate(job.end_date)}`
  return (
    <section className="si-done" aria-label="Import summary">
      <p className="si-complete">
        <CheckCircle size={22} weight="fill" aria-hidden="true" />
        Import complete · {span}
      </p>
      <div className="si-stats">
        <Stat
          icon={<Receipt size={22} weight="duotone" />}
          label="Orders imported"
          value={number.format(job.orders_imported)}
        />
        <Stat
          icon={<ForkKnife size={22} weight="duotone" />}
          label="Items imported"
          value={number.format(job.items_imported)}
        />
        <Stat
          icon={<CalendarBlank size={22} weight="duotone" />}
          label="Date span"
          value={`${number.format(job.total_days)} days`}
          detail={span}
        />
      </div>
    </section>
  )
}
