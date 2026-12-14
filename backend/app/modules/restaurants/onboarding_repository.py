# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Queries for platform-admin restaurant onboarding progress."""

from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


def list_onboarding_progress(db: Session) -> list[dict[str, Any]]:
    rows = db.execute(
        text("""
            SELECT r.id AS restaurant_id, r.name AS restaurant_name, r.created_at,
                   p.current_step, p.step_started_at, p.duration_is_estimated
            FROM restaurants r
            JOIN restaurant_onboarding_progress p ON p.restaurant_id = r.id
            WHERE r.archived_at IS NULL
            ORDER BY (p.current_step = 'complete'), p.step_started_at ASC, r.created_at ASC
        """)
    )
    return [dict(row._mapping) for row in rows]
