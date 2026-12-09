#!/usr/bin/env python
# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Makes a powr account a platform admin, or stops it being one (issue #220).

Platform admins are the powr team: they see the Access requests page and approve everyone who
joins. There is no page to grant it, so it is set here. The account must already exist. Needs
the database running (DATABASE_URL in the repository's .env). From backend/:

    python scripts/set_platform_admin.py someone@example.com
    python scripts/set_platform_admin.py someone@example.com --remove

or, with docker compose, from the repository root:

    docker compose exec backend python scripts/set_platform_admin.py someone@example.com
"""

import argparse
import sys
from pathlib import Path

# The backend folder (backend/ here, /app in the Docker container), so `app` imports either way.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import create_session_factory


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("email", help="the account's email")
    parser.add_argument("--remove", action="store_true", help="stop it being a platform admin")
    args = parser.parse_args()

    session_factory = create_session_factory(str(get_settings().database_url))
    with session_factory() as db:
        updated = db.execute(
            text(
                "UPDATE users SET is_platform_admin = :admin "
                "WHERE LOWER(email) = LOWER(:email) RETURNING id"
            ),
            {"admin": not args.remove, "email": args.email},
        ).first()
        if updated is None:
            print("No account with that email.", file=sys.stderr)
            return 1
        db.commit()
    print("Removed platform admin." if args.remove else "Now a platform admin.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
