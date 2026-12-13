# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Pydantic request and response models for the restaurant endpoints.

Phone numbers are personal data: repr=False keeps them out of any logged model, and the 422
handler in app.main never echoes submitted values.
"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class AddressPayload(BaseModel):
    """Shapes only; country-specific rules (postal code, state) are in the service."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    address_line1: str = Field(min_length=1, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str = Field(min_length=1, max_length=100)
    region: str = Field(min_length=2, max_length=2)
    postal_code: str = Field(min_length=1, max_length=20)
    country: str = Field(min_length=2, max_length=2)


class CreateRestaurantRequest(BaseModel):
    """Shapes only; the time zone, currency and phone number rules are in the service."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=255)
    time_zone: str = Field(min_length=1, max_length=64)  # IANA name, e.g. America/Toronto
    currency: str = Field(min_length=1, max_length=3)  # ISO 4217 code, e.g. CAD
    phone_number: str | None = Field(default=None, max_length=30, repr=False)


class UpdateRestaurantRequest(BaseModel):
    """Only the fields sent are changed. phone_number null removes it; name, time_zone and
    currency cannot be removed."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, max_length=255)
    time_zone: str | None = Field(default=None, max_length=64)
    currency: str | None = Field(default=None, max_length=3)
    phone_number: str | None = Field(default=None, max_length=30, repr=False)


class AddressResponse(BaseModel):
    address_line1: str
    address_line2: str | None
    city: str
    region: str
    postal_code: str
    country: str


class RestaurantResponse(BaseModel):
    id: UUID
    name: str
    # None until the restaurant enters its address
    address: AddressResponse | None
    phone_number: str | None = Field(default=None, repr=False)
    # None for restaurants created before these were asked for
    time_zone: str | None = None
    currency: str | None = None
    onboarding_completed_at: datetime | None = None
    # Whether the POS (Toast for now) is connected, so the dashboard can tell example numbers
    # from real ones; readable by every member, unlike the owner-only POS settings
    pos_connected: bool = False


class OnboardingProgressResponse(BaseModel):
    restaurant_id: UUID
    restaurant_name: str
    created_at: datetime
    current_step: Literal["toast", "address", "menu", "vendors", "name", "complete"]
    step_started_at: datetime
    duration_is_estimated: bool


class ArchiveRestaurantResponse(BaseModel):
    message: str = "Restaurant archived."


class MemberResponse(BaseModel):
    user_id: UUID
    email: EmailStr
    first_name: str | None
    last_name: str | None
    role: str


class UpdateMemberRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["owner", "kitchen_manager"]


class RemoveMemberResponse(BaseModel):
    message: str = "Member removed."


class RegionResponse(BaseModel):
    code: str
    name: str


class CountryResponse(BaseModel):
    code: str
    name: str
    region_label: str
    postal_label: str
    regions: list[RegionResponse]
