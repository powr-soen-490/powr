// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { RecipeCoverage } from '../../api/usage'
import type { PageId } from '../../layout/navigation'
import { parseDay } from './usageData'

const SHORT = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric' })
const shortDate = (day: string) => SHORT.format(parseDay(day))
const plates = (count: string) =>
  Number(count).toLocaleString('en-US', { maximumFractionDigits: 0 })

// Whole percent of recent sales the recipes cover; never "100%" while some dish has none.
function coveredPercent(coverage: RecipeCoverage): number {
  const percent = Math.round(Number(coverage.mapped_share) * 100)
  return Number(coverage.unmapped_plates) > 0 ? Math.min(percent, 99) : percent
}

// Dishes sold without a recipe add nothing to ingredient usage, so the page says which ones
// they are, and warns that every amount may be low when recipes cover under 80% of sales.
export function Coverage({
  coverage,
  onNavigate,
}: {
  coverage: RecipeCoverage
  onNavigate?: (page: PageId) => void
}) {
  if (Number(coverage.unmapped_plates) === 0) return null
  const low = coverage.low_coverage
  return (
    <section
      className={`alert ${low ? 'warning' : 'neutral'} fc-coverage`}
      aria-label="Recipe coverage"
    >
      <strong>{low ? 'Amounts may be low' : 'Some dishes have no recipe yet'}</strong>
      <p>
        Recipes cover {coveredPercent(coverage)}% of your sales from {shortDate(coverage.start)} to{' '}
        {shortDate(coverage.end)}. Dishes without a recipe aren't counted in ingredient usage or the
        forecast.
      </p>
      <p>
        No recipe yet:{' '}
        {coverage.top_unmapped
          .map((dish) => `${dish.name} (${plates(dish.plates)} sold)`)
          .join(', ')}
      </p>
      {onNavigate && (
        <button
          type="button"
          className="link fc-coverage-action"
          onClick={() => onNavigate('menu')}
        >
          Add recipes in Menu Mapping
        </button>
      )}
    </section>
  )
}
