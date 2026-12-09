# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Pydantic request and response models for the invite endpoints."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.core.config import get_settings


class CreateInviteRequest(BaseModel):
    email: EmailStr


class CreateInviteResponse(BaseModel):
    invite_id: UUID
    email: EmailStr
    role: str
    expires_at: datetime
    # Shown once: only its hash is stored, so a lost link has to be re-created.
    token: str
    accept_path: str


class AcceptInviteRequest(BaseModel):
    token: str = Field(..., min_length=1, max_length=255)
    password: str
    eula_accepted: bool = False
    # Left out by a client: the version the server currently asks for.
    eula_version: str = Field(
        default_factory=lambda: get_settings().current_eula_version, max_length=50
    )


class AcceptInviteResponse(BaseModel):
    user_id: UUID
    # Null for an owner invite: the owner adds their restaurant after logging in.
    restaurant_id: UUID | None
    email: EmailStr
    role: str
    message: str = "Account created. You can now log in."


class JoinInviteRequest(BaseModel):
    token: str = Field(..., min_length=1, max_length=255)


class JoinInviteResponse(BaseModel):
    restaurant_id: UUID
    role: str
    message: str = "You joined the restaurant. Switch to it to start working there."


class RevokeInviteResponse(BaseModel):
    message: str = "Invite revoked."
