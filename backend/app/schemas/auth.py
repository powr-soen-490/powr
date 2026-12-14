# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Pydantic request and response models for authentication endpoints.

Phone numbers and addresses are personal data: repr=False keeps them out of any logged model, and
the 422 handler in app.main never echoes submitted values.
"""

from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.core.config import get_settings


class SignupRequest(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(..., repr=False)
    phone_number: str | None = Field(default=None, max_length=30, repr=False)
    address: str | None = Field(default=None, max_length=255, repr=False)
    eula_accepted: bool = False
    # Left out by a client: the version the server currently asks for.
    eula_version: str = Field(
        default_factory=lambda: get_settings().current_eula_version, max_length=50
    )


class SessionUser(BaseModel):
    """The signed-in user. The restaurant fields are null when there is no current restaurant."""

    user_id: UUID
    email: EmailStr
    restaurant_id: UUID | None
    restaurant_name: str | None = None
    role: str | None
    # A powr team member, who sees the Access requests page (issue #220).
    is_platform_admin: bool = False


class SignupResponse(SessionUser):
    first_name: str
    last_name: str
    message: str = "Account created."


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class LoginResponse(SessionUser):
    first_name: str | None = None
    message: str = "Logged in successfully."


class RestaurantMembershipResponse(BaseModel):
    restaurant_id: UUID
    restaurant_name: str
    role: str


class MeResponse(SessionUser):
    first_name: str | None
    last_name: str | None
    phone_number: str | None = Field(repr=False)
    address: str | None = Field(repr=False)
    # Every restaurant the user can pick as the current one, oldest membership first.
    restaurants: list[RestaurantMembershipResponse]


class CurrentRestaurantRequest(BaseModel):
    restaurant_id: UUID


class LogoutResponse(BaseModel):
    message: str = "Logged out successfully."


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str = "If an account exists for that email, we'll send you a password reset link."


class ResetPasswordRequest(BaseModel):
    token: str = Field(repr=False)
    password: str = Field(max_length=128, repr=False)
