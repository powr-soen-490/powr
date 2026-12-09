# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Owner-only endpoints showing the current restaurant's POS logins (/api/pos/credentials).

Each login belongs to one of the restaurant's POS connections and is saved by connecting (for
Toast, PUT /api/pos/toast/connection). These endpoints only show its client ID and whether it
needs a reconnect: never the secret, the access token or its expiry.
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.auth import OwnerDep
from app.core.database import get_db
from app.modules.pos import credential_service
from app.schemas.pos import PosCredentialsResponse, PosProvider

router = APIRouter(prefix="/api/pos", tags=["pos"])
DbSession = Annotated[Session, Depends(get_db)]
logger = logging.getLogger(__name__)


@router.get("/credentials/all", response_model=list[PosCredentialsResponse])
def list_pos_credentials(user: OwnerDep, db: DbSession) -> list[PosCredentialsResponse]:
    """The logins of every POS the current restaurant is connected to."""
    try:
        logins = credential_service.list_login_summaries(db, user.restaurant_id)
    except credential_service.ConnectionStorageError as exc:
        # The service logged a summary of the cause; the cause itself can quote saved secrets.
        logger.warning("Failed to list the POS logins of restaurant %s", user.restaurant_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list POS credentials due to a database error.",
        ) from exc
    return [PosCredentialsResponse.model_validate(row) for row in logins]


@router.get("/credentials", response_model=PosCredentialsResponse)
def get_pos_credentials(
    pos_name: PosProvider,
    user: OwnerDep,
    db: DbSession,
) -> PosCredentialsResponse:
    """The current restaurant's login to the given POS, or 404 when it is not connected."""
    try:
        login = credential_service.get_login_summary(db, user.restaurant_id, pos_name)
    except credential_service.ConnectionStorageError as exc:
        logger.warning("Failed to get the %s login of restaurant %s", pos_name, user.restaurant_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get POS credentials due to a database error.",
        ) from exc
    if login is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="POS credentials not found for this provider.",
        )
    return PosCredentialsResponse.model_validate(login)
