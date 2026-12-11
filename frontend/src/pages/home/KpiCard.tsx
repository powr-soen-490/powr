// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { ReactNode } from 'react'
import { Info, type Icon as PhosphorIcon } from '@phosphor-icons/react'
import { CountUp } from '../../components/CountUp'

// One "How POWR is doing" number: icon and label, the value, then one bottom line, so all
// cards read the same way. The "i" explains what the number means.
export function KpiCard({
  icon: CardIcon,
  label,
  value,
  unit,
  explain,
  children,
}: {
  icon: PhosphorIcon
  label: string
  value: string
  unit?: string
  explain: string
  children: ReactNode
}) {
  return (
    <div className="card home-kpi">
      <div className="home-kpi-head">
        <CardIcon size={18} weight="duotone" aria-hidden="true" />
        <span>{label}</span>
        <button
          type="button"
          className="home-kpi-info"
          aria-label={`About ${label.toLowerCase()}: ${explain}`}
          title={explain}
        >
          <Info size={16} aria-hidden="true" />
        </button>
      </div>
      <p className="home-kpi-value">
        <CountUp value={value} />
        {unit && <span>{unit}</span>}
      </p>
      <div className="home-kpi-foot">{children}</div>
    </div>
  )
}
