# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Request and response models for the powr team's Access requests page (issue #220)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr


class InviteOwnerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class AccessRequestResponse(BaseModel):
    id: UUID
    role: Literal["owner", "kitchen_manager"]
    email: EmailStr
    status: Literal["pending", "approved", "declined", "waitlist"]
    # The restaurant a kitchen manager joins; null for an owner
    restaurant_id: UUID | None
    restaurant_name: str | None
    # Who asked (an owner or an admin); null when the person asked themselves
    requested_by_email: str | None
    decided_by_email: str | None
    decided_at: datetime | None
    created_at: datetime
    # The link sent once approved: when it expires, and when it was used
    invite_expires_at: datetime | None
    invite_accepted_at: datetime | None


class AccessDecisionResponse(BaseModel):
    request: AccessRequestResponse
    # False when the email could not be sent; the decision still stands
    email_sent: bool
