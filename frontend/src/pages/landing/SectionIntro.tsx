// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { ReactNode } from 'react'

// The small label, heading and lead line that open each section.
export function SectionIntro({
  id,
  eyebrow,
  title,
  lead,
}: {
  id: string
  eyebrow: string
  title: ReactNode
  lead?: string
}) {
  return (
    <>
      <p className="landing-eyebrow">{eyebrow}</p>
      <h2 id={id} className="landing-h2">
        {title}
      </h2>
      {lead && <p className="landing-lead">{lead}</p>}
    </>
  )
}
