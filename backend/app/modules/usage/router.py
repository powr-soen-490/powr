# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Restaurant-scoped ingredient usage endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.auth import OwnerDep
from app.core.database import get_db
from app.modules.usage import service
from app.schemas.usage import UsageRecomputed

router = APIRouter(prefix="/api/usage", tags=["usage"])
DbSession = Annotated[Session, Depends(get_db)]
STORAGE_ERROR = "Could not recalculate ingredient usage. Try again."


@router.post("/recompute", response_model=UsageRecomputed)
def recompute(user: OwnerDep, db: DbSession) -> UsageRecomputed:
    """Recalculate the restaurant's whole ingredient usage. Owners only."""
    try:
        result = service.recompute_all_usage(db, restaurant_id=user.restaurant_id)
    except service.UsageStorageError as error:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail=STORAGE_ERROR) from error
    return UsageRecomputed(rows=result.rows)
