# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Fixtures shared by the integration tests (the root conftest.py holds the database ones)."""

from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, Engine

from app.core.database import migrate_up


@pytest.fixture
def migrated(scratch_engine: Engine) -> Iterator[Connection]:
    """A connection to a throwaway database with every schema script applied."""
    migrate_up(scratch_engine)
    with scratch_engine.connect() as connection:
        yield connection


@pytest.fixture
def vendors_page_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Turns on the page_inventory flag that guards /api/vendors, without Flagsmith."""
    monkeypatch.setattr("app.core.feature_flags.is_feature_enabled", lambda _flag, _settings: True)
