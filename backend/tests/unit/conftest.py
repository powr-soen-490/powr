# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Fixtures shared by the unit tests (the root conftest.py holds the app-wide ones)."""

import pytest

from tests.unit.toast_fakes import FakeToast


@pytest.fixture
def toast() -> FakeToast:
    """A fake Toast with no replies queued. Test files that need canned replies (menus,
    orders, restaurants) override this fixture with their own."""
    return FakeToast()
