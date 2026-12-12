// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { MenuOverview } from '../../api/recipes'

// How much of the menu the forecast can already count: dishes mapped, and their share of sales,
// which is what matters (a mapped best seller counts for more than ten mapped side dishes).
export function MappingProgress({
  coverage,
  percent,
}: {
  coverage: MenuOverview['coverage']
  percent: (share: string | null) => string
}) {
  const sales = percent(coverage.revenue_share)
  const width =
    coverage.revenue_share === null ? 0 : Math.min(100, Number(coverage.revenue_share) * 100)
  return (
    <section className="mm-progress" aria-label="Mapping progress">
      <div className="mm-progress-head">
        <strong>
          {coverage.items_mapped} of {coverage.items_total} mapped
        </strong>
        <span>{sales} of sales</span>
      </div>
      <span
        className="mm-progress-bar"
        role="img"
        aria-label={`${sales} of the last 90 days' sales are mapped`}
      >
        <span style={{ width: `${width}%` }} />
      </span>
      <p>
        Start with the best sellers: they are at the top of the list and count most in the forecast.
      </p>
    </section>
  )
}
