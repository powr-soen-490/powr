// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// A forecast whose backtest did not beat "same as last week" still goes live, so it reflects
// the latest sales, but the owner is told to plan with more margin (issue #164).
export function ConfidenceNotice({ show }: { show: boolean | undefined }) {
  if (!show) return null
  return (
    <section className="alert warning fc-coverage" aria-label="Forecast confidence">
      <strong>Plan with extra margin</strong>
      <p>
        On your recent sales, this forecast was not more accurate than repeating last week. It still
        includes your latest sales, so use it, but check key amounts before ordering.
      </p>
    </section>
  )
}
