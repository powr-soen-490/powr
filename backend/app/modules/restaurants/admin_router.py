# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Platform-admin endpoints for restaurant onboarding progress."""

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.auth import PlatformAdminDep
from app.core.database import get_db
from app.modules.restaurants import onboarding_service
from app.schemas.restaurants import OnboardingProgressResponse

router = APIRouter(prefix="/api/admin", tags=["restaurant onboarding"])
DbSession = Annotated[Session, Depends(get_db)]


@router.get("/onboarding-progress", response_model=list[OnboardingProgressResponse])
def list_onboarding_progress(
    _admin: PlatformAdminDep, db: DbSession
) -> list[OnboardingProgressResponse]:
    try:
        progress = onboarding_service.list_progress(db)
    except onboarding_service.OnboardingProgressStorageError as exc:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not load restaurant onboarding progress. Try again.",
        ) from exc
    return [OnboardingProgressResponse(**asdict(item)) for item in progress]
