// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { CurrencyDollar, Target } from '@phosphor-icons/react'
import { Segmented } from '../../components/Segmented'
import { KpiCard } from './KpiCard'

const PERIODS: Record<string, string> = {
  Week: 'Last 7 days vs previous 7',
  Month: 'Last 30 days vs previous 30',
  Year: 'Last 12 months vs previous 12',
}

export function HowPowrIsDoing() {
  const [period, setPeriod] = useState('Month')
  return (
    <section className="home-doing" aria-labelledby="home-doing">
      <div className="home-section-head">
        <h2 id="home-doing" className="home-section-title">
          How POWR is doing
        </h2>
        <Segmented
          label="Period"
          options={Object.keys(PERIODS)}
          value={period}
          onChange={setPeriod}
        />
      </div>
      <span className="label">{PERIODS[period]}</span>
      <KpiCard
        icon={Target}
        label="Forecast accuracy"
        value="91"
        unit="%"
        explain="How close the forecast was to what you really used, ingredient by ingredient."
      >
        <span className="up">↑ 3 pts vs last month</span>
      </KpiCard>
      <KpiCard
        icon={CurrencyDollar}
        label="Food cost"
        value="29"
        unit="% of sales"
        explain="What you spent on ingredients, divided by your sales. Most restaurants aim for 28–32%."
      >
        <div className="home-target" role="img" aria-label="29% is inside the 28 to 32% target">
          <span className="home-target-band" />
          <span className="home-target-mark" />
        </div>
        <span className="label">Target 28–32% · on track</span>
      </KpiCard>
    </section>
  )
}
