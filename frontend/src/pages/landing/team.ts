// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// The team on the About section: GitHub handles only, by role, lead first (#230).
export type TeamRole = 'teamLead' | 'backend' | 'pos' | 'forecasting' | 'frontend'

export interface TeamMember {
  handle: string
  lead?: boolean
}

export const TEAM: { role: TeamRole; members: TeamMember[] }[] = [
  { role: 'teamLead', members: [{ handle: 'gabrielshufelt' }] },
  { role: 'backend', members: [{ handle: 'Riasy7', lead: true }, { handle: 'katzmaria' }, { handle: 'yassinehajou' }] },
  { role: 'pos', members: [{ handle: 'rol3293', lead: true }, { handle: 'JeremyOroc' }] },
  {
    role: 'forecasting',
    members: [{ handle: 'RedSquirrels', lead: true }, { handle: 'dmoos42' }, { handle: 'darkexcution' }],
  },
  { role: 'frontend', members: [{ handle: 'Daniel2534', lead: true }, { handle: 'fuji2828' }] },
]
