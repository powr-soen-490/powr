# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""How requests reach Toast: the real API, or the recorded week for local development."""

import httpx2

from app.core.config import get_settings
from app.integrations.pos.toast.recorded import recorded_toast_transport


def toast_transport() -> httpx2.BaseTransport | None:
    """How requests reach Toast: None for the real API, or the recorded week when
    TOAST_USE_RECORDED_DATA is on for local development."""
    if get_settings().toast_use_recorded_data:
        return recorded_toast_transport()
    return None
