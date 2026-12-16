# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""The promotion gate's rules (issue #164): new sales are never held back; only a change of
settings that scores worse than the live settings is refused."""

import uuid
from decimal import Decimal

from app.modules.forecasting.promotion import Scores, decide

LIVE = uuid.uuid4()
NAIVE = Decimal("0.40")


def scores(wape: str | None, coverage: str | None = "0.90") -> Scores:
    return Scores(
        wape=None if wape is None else Decimal(wape),
        p90_coverage=None if coverage is None else Decimal(coverage),
    )


def test_a_first_run_goes_live_even_when_it_does_not_beat_seasonal_naive() -> None:
    good = decide(candidate=scores("0.20"), seasonal_naive_wape=NAIVE, live=None, live_run_id=None)
    weak = decide(candidate=scores("0.45"), seasonal_naive_wape=NAIVE, live=None, live_run_id=None)

    assert (good.promote, good.low_confidence) == (True, False)
    assert (weak.promote, weak.low_confidence) == (True, True)
    assert "shown as low confidence" in weak.reason


def test_a_run_with_the_live_settings_always_goes_live_with_the_latest_sales() -> None:
    # A slow or unusual week can make the model worse than "last week again": the run still
    # goes live, flagged, rather than leaving an older forecast without the latest sales.
    decision = decide(
        candidate=scores("0.45"), seasonal_naive_wape=NAIVE, live=None, live_run_id=LIVE
    )

    assert decision.promote is True
    assert decision.low_confidence is True
    assert decision.reason.startswith("Same settings as the live run")


def test_new_settings_with_a_worse_wape_on_the_same_days_are_refused() -> None:
    decision = decide(
        candidate=scores("0.25"),
        seasonal_naive_wape=NAIVE,
        live=scores("0.2499"),
        live_run_id=LIVE,
    )

    assert decision.promote is False
    assert "worse than the live run's" in decision.reason
    assert "WAPE 0.2500 vs 0.2499" in decision.reason


def test_new_settings_whose_p90_covers_clearly_fewer_days_are_refused() -> None:
    # Better P50 but a P90 that sells out more often: orders would run short.
    worse = decide(
        candidate=scores("0.20", coverage="0.80"),
        seasonal_naive_wape=NAIVE,
        live=scores("0.25", coverage="0.90"),
        live_run_id=LIVE,
    )
    within_tolerance = decide(
        candidate=scores("0.20", coverage="0.86"),
        seasonal_naive_wape=NAIVE,
        live=scores("0.25", coverage="0.90"),
        live_run_id=LIVE,
    )

    assert worse.promote is False
    assert "P90 coverage 80.0% vs 90.0%" in worse.reason
    assert within_tolerance.promote is True


def test_new_settings_as_good_as_the_live_ones_go_live() -> None:
    decision = decide(
        candidate=scores("0.25"), seasonal_naive_wape=NAIVE, live=scores("0.25"), live_run_id=LIVE
    )

    assert decision.promote is True
    assert decision.low_confidence is False


def test_new_settings_with_nothing_to_score_are_refused() -> None:
    decision = decide(
        candidate=scores(None), seasonal_naive_wape=NAIVE, live=scores("0.25"), live_run_id=LIVE
    )

    assert decision.promote is False
    assert "no sales to score" in decision.reason


def test_the_decision_is_saved_as_json_with_exact_decimals() -> None:
    decision = decide(
        candidate=scores("0.2", coverage="0.9"),
        seasonal_naive_wape=Decimal("0.3"),
        live=scores("0.21", coverage="0.88"),
        live_run_id=LIVE,
    )

    assert decision.as_json() == {
        "promoted": True,
        "low_confidence": False,
        "reason": decision.reason,
        "candidate_wape": "0.2",
        "candidate_p90_coverage": "0.9",
        "seasonal_naive_wape": "0.3",
        "compared_with_live_settings": True,
        "live_wape": "0.21",
        "live_p90_coverage": "0.88",
        "live_run_id": str(LIVE),
    }
