// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// The team on the About section: GitHub handles only, the team lead, then each area with its lead
// first (#230). Some people are in more than one area.
export type TeamArea = 'teamLead' | 'ml' | 'pos' | 'devops' | 'frontend' | 'onboarding' | 'docs'

export interface TeamMember {
  handle: string
  lead?: boolean
}

export const TEAM: { area: TeamArea; members: TeamMember[] }[] = [
  { area: 'teamLead', members: [{ handle: 'gabrielshufelt' }] },
  {
    area: 'ml',
    members: [
      { handle: 'gabrielshufelt', lead: true },
      { handle: 'RedSquirrels' },
      { handle: 'dmoos42' },
      { handle: 'Riasy7' },
    ],
  },
  {
    area: 'pos',
    members: [{ handle: 'rol3293', lead: true }, { handle: 'JeremyOroc' }, { handle: 'dmoos42' }],
  },
  { area: 'devops', members: [{ handle: 'darkexcution', lead: true }, { handle: 'dmoos42' }] },
  {
    area: 'frontend',
    members: [
      { handle: 'fuji2828', lead: true },
      { handle: 'Daniel2534' },
      { handle: 'RedSquirrels' },
    ],
  },
  { area: 'onboarding', members: [{ handle: 'yassinehajou', lead: true }, { handle: 'Riasy7' }] },
  {
    area: 'docs',
    members: [
      { handle: 'katzmaria', lead: true },
      { handle: 'Daniel2534' },
      { handle: 'JeremyOroc' },
    ],
  },
]
