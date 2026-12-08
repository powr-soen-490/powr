# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Pydantic request and response models for the restaurant endpoints."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AddressPayload(BaseModel):
    """Shapes only; country-specific rules (postal code, state) are in the service."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    address_line1: str = Field(min_length=1, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str = Field(min_length=1, max_length=100)
    region: str = Field(min_length=2, max_length=2)
    postal_code: str = Field(min_length=1, max_length=20)
    country: str = Field(min_length=2, max_length=2)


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
    # Whether the POS (Toast for now) is connected, so the dashboard can tell example numbers
    # from real ones; readable by every member, unlike the owner-only POS settings
    pos_connected: bool


class RegionResponse(BaseModel):
    code: str
    name: str


class CountryResponse(BaseModel):
    code: str
    name: str
    region_label: str
    postal_label: str
    regions: list[RegionResponse]
