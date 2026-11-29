# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""POS endpoints under /api/pos: credentials, and the Toast connection, data and imports."""

from fastapi import APIRouter

from app.api.pos.credentials import router as credentials_router
from app.api.pos.toast import router as toast_router
from app.api.pos.toast_connection import router as toast_connection_router
from app.api.pos.toast_import import router as toast_import_router

router = APIRouter()
router.include_router(credentials_router)
router.include_router(toast_router)
router.include_router(toast_connection_router)
router.include_router(toast_import_router)
