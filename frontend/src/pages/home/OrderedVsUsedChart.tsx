// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

const WEEKS = [
  { week: 'Sep 14', ordered: 118, used: 92 },
  { week: 'Sep 21', ordered: 112, used: 94 },
  { week: 'Sep 28', ordered: 104, used: 93 },
  { week: 'Oct 5', ordered: 98, used: 95 },
]

const TICKS = [0, 40, 80, 120]
const TOP = 16
const BOTTOM = 196
const LEFT = 52
const SCALE = (BOTTOM - TOP) / 120

const y = (kg: number) => BOTTOM - kg * SCALE

// Weekly kilograms ordered next to kilograms used, with a kg scale so nobody has to guess.
export function OrderedVsUsedChart() {
  const first = WEEKS[0].ordered - WEEKS[0].used
  const last = WEEKS[WEEKS.length - 1].ordered - WEEKS[WEEKS.length - 1].used
  const drop = Math.round(((first - last) / first) * 100)

  return (
    <>
      <p className="home-chart-message">
        Over-ordering is down {drop}% since {WEEKS[0].week} ({first} kg → {last} kg)
      </p>
      <svg
        viewBox="0 0 520 220"
        className="home-chart"
        role="img"
        aria-label={`Kilograms ordered versus used per week; the gap shrinks from ${first} kg to ${last} kg`}
      >
        {TICKS.map((tick) => (
          <g key={tick}>
            <line x1={LEFT} x2="512" y1={y(tick)} y2={y(tick)} stroke={tick === 0 ? 'var(--color-border-strong)' : 'var(--color-divider)'} />
            <text x={LEFT - 10} y={y(tick) + 4} fontSize="12" textAnchor="end" fill="var(--color-text-muted)">{tick} kg</text>
          </g>
        ))}
        {WEEKS.map((w, i) => {
          const x = LEFT + 30 + i * 112
          return (
            <g key={w.week}>
              <rect x={x} y={y(w.ordered)} width="30" height={w.ordered * SCALE} rx="3" fill="var(--color-chart-light)" />
              <rect x={x + 34} y={y(w.used)} width="30" height={w.used * SCALE} rx="3" fill="var(--color-primary)" />
              <text x={x + 32} y="214" fontSize="12" textAnchor="middle" fill="var(--color-text-muted)">{w.week}</text>
            </g>
          )
        })}
      </svg>
    </>
  )
}
