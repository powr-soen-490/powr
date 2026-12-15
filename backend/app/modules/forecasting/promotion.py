# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""The promotion gate: may a new run's forecasts replace the live ones? (issue #164)

New sales are never held back. A run trained with the same settings as the live run (every
normal scheduled run), or a restaurant's first run, always goes live, so the forecast follows
the latest sales and trends. If its backtest does not beat seasonal naive (last week again), it
is marked low confidence so the owner plans with more margin, instead of being hidden.

Only a change of settings can be rejected: it must be no worse than the live settings on the
same backtest days, in WAPE (the P50 the forecast shows) and in P90 coverage (orders size
safety stock from P90). Comparing with the WAPE saved on the live run would compare different
weeks, and scoring the live run's saved models on the new weeks would test them on days they
were trained on, so the live settings are backtested again on the new run's origins.
"""

from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

# How far P90 coverage may drop below the live settings' before a settings change is refused.
P90_COVERAGE_TOLERANCE = Decimal("0.05")


@dataclass(frozen=True)
class Scores:
    """Backtest scores of one set of settings on the candidate's origins."""

    wape: Decimal | None
    p90_coverage: Decimal | None


@dataclass(frozen=True)
class GateDecision:
    promote: bool
    # true when the backtest did not beat seasonal naive: shown to the owner as a notice
    low_confidence: bool
    reason: str
    candidate: Scores
    seasonal_naive_wape: Decimal | None
    # the live settings' scores on the same days; None when the settings did not change
    live: Scores | None
    live_run_id: UUID | None

    def as_json(self) -> dict[str, object]:
        """A JSON-ready summary for forecast_runs.metrics; decimals are strings."""
        return {
            "promoted": self.promote,
            "low_confidence": self.low_confidence,
            "reason": self.reason,
            "candidate_wape": _text(self.candidate.wape),
            "candidate_p90_coverage": _text(self.candidate.p90_coverage),
            "seasonal_naive_wape": _text(self.seasonal_naive_wape),
            "compared_with_live_settings": self.live is not None,
            "live_wape": None if self.live is None else _text(self.live.wape),
            "live_p90_coverage": None if self.live is None else _text(self.live.p90_coverage),
            "live_run_id": None if self.live_run_id is None else str(self.live_run_id),
        }


def decide(
    *,
    candidate: Scores,
    seasonal_naive_wape: Decimal | None,
    live: Scores | None,
    live_run_id: UUID | None,
) -> GateDecision:
    """Promote unless changed settings (live is given) score worse than the live settings."""
    low_confidence = not _beats(candidate.wape, seasonal_naive_wape)
    problems = [] if live is None else _regressions(candidate, live)
    if problems:
        reason = "The new settings are worse than the live run's on the same backtest days: "
        reason += "; ".join(problems) + "."
    elif live_run_id is None:
        reason = "First run for this restaurant."
    elif live is None:
        reason = "Same settings as the live run, retrained on the latest sales."
    else:
        reason = "The new settings are no worse than the live run's on the same backtest days."
    if low_confidence and not problems:
        reason += " It did not beat seasonal naive, so it is shown as low confidence."
    return GateDecision(
        promote=not problems,
        low_confidence=low_confidence,
        reason=reason,
        candidate=candidate,
        seasonal_naive_wape=seasonal_naive_wape,
        live=live,
        live_run_id=live_run_id,
    )


def _regressions(candidate: Scores, live: Scores) -> list[str]:
    problems: list[str] = []
    if candidate.wape is None:
        problems.append("the backtest had no sales to score")
    elif live.wape is not None and candidate.wape > live.wape:
        problems.append(f"WAPE {candidate.wape:.4f} vs {live.wape:.4f}")
    if (
        candidate.p90_coverage is not None
        and live.p90_coverage is not None
        and candidate.p90_coverage < live.p90_coverage - P90_COVERAGE_TOLERANCE
    ):
        problems.append(f"P90 coverage {candidate.p90_coverage:.1%} vs {live.p90_coverage:.1%}")
    return problems


def _beats(wape: Decimal | None, baseline: Decimal | None) -> bool:
    return wape is not None and baseline is not None and wape < baseline


def _text(value: Decimal | None) -> str | None:
    return None if value is None else str(value)
