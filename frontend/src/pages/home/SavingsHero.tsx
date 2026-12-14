// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { CountUp } from '../../components/CountUp'

// Food ordered but not used, per week; the last week is the goal reached, so it is green.
const WEEKS = [
  { week: 'Sep 14', kg: 26 },
  { week: 'Sep 21', kg: 18 },
  { week: 'Sep 28', kg: 11 },
  { week: 'Oct 5', kg: 3 },
]

function tone(index: number): string {
  if (index === 0) return 'bad'
  return index === WEEKS.length - 1 ? 'good' : 'mid'
}

// The headline of the dashboard: what POWR saved this month, in dollars first.
export function SavingsHero({ restaurant }: { restaurant: string }) {
  const max = Math.max(...WEEKS.map((w) => w.kg))
  return (
    <section className="home-hero" aria-labelledby="home-hero-title">
      <div className="home-hero-text">
        <p id="home-hero-title">This month, POWR saved {restaurant}</p>
        <p className="home-hero-amount">
          <CountUp value="$610" />
        </p>
        <p>
          and <strong>42 kg</strong> of food that didn't end up in the bin. That's{' '}
          <strong>12% better</strong> than last month.
        </p>
      </div>
      <figure className="home-hero-chart">
        <div
          className="home-hero-bars"
          role="img"
          aria-label="Food over-ordered each week: 26 kg on Sep 14, 18 kg on Sep 21, 11 kg on Sep 28, 3 kg on Oct 5"
        >
          {WEEKS.map((w, i) => (
            <div key={w.week} className="home-hero-week">
              <span className={`home-hero-value ${tone(i)}`}>+{w.kg} kg</span>
              <span className="home-hero-track">
                <span
                  className={`home-hero-bar ${tone(i)}`}
                  style={{ height: `${Math.max(6, (w.kg / max) * 100)}%` }}
                />
              </span>
              <span className="home-hero-week-label">{w.week}</span>
            </div>
          ))}
        </div>
        <figcaption>Food over-ordered each week</figcaption>
      </figure>
    </section>
  )
}
