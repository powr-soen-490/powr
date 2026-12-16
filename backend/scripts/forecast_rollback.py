#!/usr/bin/env python
# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Lists a restaurant's forecast runs, or rolls its forecasts back to an earlier run (#164).

A rollback forecasts the next 14 days again and makes that the live forecast, with no
redeploy. Any run that went live (done) can be restored: the live run and the one before it
restore in seconds from their saved models; older runs, whose models were deleted, are
retrained with their saved settings, which takes a few minutes. Needs the database running
(DATABASE_URL in the repository's .env). From backend/:

    python scripts/forecast_rollback.py list --restaurant <id>
    python scripts/forecast_rollback.py restore --restaurant <id> --run <run id>

or with docker compose, from the repository root (on Render, the same command from the forecast
worker's shell):

    docker compose exec ml python scripts/forecast_rollback.py list --restaurant <id>
"""

import argparse
import sys
from pathlib import Path
from uuid import UUID

# The backend folder (backend/ here, /app in the Docker container), so `app` imports either way.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings
from app.core.database import create_session_factory
from app.modules.forecasting.lifecycle_service import list_runs
from app.modules.forecasting.rollback_service import RollbackError, rollback

TOAST = "TOAST"


def main() -> int:
    args = _parser().parse_args()
    session_factory = create_session_factory(str(get_settings().database_url))
    with session_factory() as db:
        if args.command == "list":
            runs = list_runs(db, restaurant_id=args.restaurant, limit=args.limit)
            print(f"{'Run':38}{'Created (UTC)':18}{'Status':10}{'WAPE':>8}{'Naive':>8}  Models")
            for run in runs:
                marker = "  LIVE" if run.is_live else ""
                print(
                    f"{run.run_id!s:38}{run.created_at:%Y-%m-%d %H:%M}  {run.status:10}"
                    f"{_short(run.model_wape):>8}{_short(run.seasonal_naive_wape):>8}"
                    f"  {'yes' if run.has_models else 'no':6}{marker}"
                )
            return 0
        try:
            result = rollback(db, restaurant_id=args.restaurant, provider=TOAST, to_run_id=args.run)
        except RollbackError as error:
            print(f"Not rolled back: {error}", file=sys.stderr)
            return 1
    print(f"Run {result.run_id} is now live, with {len(result.forecasts)} dish-day forecasts")
    print(f"from the models of run {args.run}.")
    return 0


def _short(wape: str | None) -> str:
    return "-" if wape is None else f"{float(wape):.3f}"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="the latest runs, with the live one marked")
    listing.add_argument("--restaurant", type=UUID, required=True)
    listing.add_argument("--limit", type=int, default=10)
    restore = commands.add_parser("restore", help="make an earlier run's models live again")
    restore.add_argument("--restaurant", type=UUID, required=True)
    restore.add_argument("--run", type=UUID, required=True, help="the run to restore")
    return parser


if __name__ == "__main__":
    sys.exit(main())
