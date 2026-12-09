# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Response models for ingredient usage."""

from pydantic import BaseModel


class UsageRecomputed(BaseModel):
    rows: int  # day, dish and ingredient rows saved
