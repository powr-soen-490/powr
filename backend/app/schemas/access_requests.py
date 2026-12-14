# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Request and response models for the powr team's Access requests page (issue #220) and the
landing page's request-access form (issue #234)."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, StringConstraints

Required = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class InviteOwnerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class OwnerAccessRequest(BaseModel):
    """What a restaurant owner sends from the landing page to ask for access."""

    model_config = ConfigDict(extra="forbid")

    name: Annotated[Required, StringConstraints(max_length=200)]
    email: EmailStr
    restaurant_name: Annotated[Required, StringConstraints(max_length=200)]
    city: Annotated[Required, StringConstraints(max_length=100)]
    # Requests from restaurants not on Toast go to the waitlist
    pos: Literal["toast", "other"]
    website: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    # The form's hidden honeypot field. Accepted here so the form's payload is valid; dropping
    # the requests that fill it in comes with the spam protection of issue #234.
    company_fax: Annotated[str, StringConstraints(max_length=200)] = ""


class AccessRequestResponse(BaseModel):
    id: UUID
    role: Literal["owner", "kitchen_manager"]
    email: EmailStr
    status: Literal["pending", "approved", "declined", "waitlist"]
    # The restaurant a kitchen manager joins; null for an owner
    restaurant_id: UUID | None
    # The kitchen manager's restaurant, or the one an owner named on the landing page
    restaurant_name: str | None
    # What an owner told us on the landing page; null for everyone else
    requester_name: str | None
    city: str | None
    pos: Literal["toast", "other"] | None
    website: str | None
    note: str | None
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
