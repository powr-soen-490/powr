# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
# Human-authored baseline: 50% or more human-written; human-authors: Yassine Hajou
"""FastAPI application entry point. uvicorn serves ``app.main:app``."""

import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.auth import router as auth_router
from app.api.health import router as health_router
from app.api.ingredients import router as ingredients_router
from app.api.password_reset import router as password_reset_router
from app.api.pos import router as pos_router
from app.api.recipes import router as recipes_router
from app.core.config import DEPLOYED_ENVIRONMENTS, Settings, get_settings
from app.core.database import CONNECT_TIMEOUT_SECONDS, create_session_factory
from app.core.logging_config import configure_logging, describe_database_error
from app.core.request_id import REQUEST_ID_HEADER, RequestIdMiddleware
from app.modules.access_requests.router import public_router as public_access_requests_router
from app.modules.access_requests.router import router as access_requests_router
from app.modules.auth import service as auth_service
from app.modules.forecasting.router import router as forecasting_router
from app.modules.invites.router import router as invites_router
from app.modules.marketplace.router import router as marketplace_router
from app.modules.pos import import_service
from app.modules.restaurants.admin_router import router as restaurant_admin_router
from app.modules.restaurants.router import router as restaurants_router
from app.modules.usage.router import router as usage_router
from app.modules.vendors.router import router as vendors_router

logger = logging.getLogger(__name__)


async def http_exception_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Ensures all HTTPExceptions return a uniform {"detail": "<string>"} payload."""
    detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": detail},
        headers=exc.headers,
    )


async def validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Flattens Pydantic 422 validation errors into the same {"detail": "<string>"} shape."""
    messages: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", []) if part != "body")
        msg = err.get("msg", "Invalid input")
        messages.append(f"{loc}: {msg}" if loc else msg)

    detail = "; ".join(messages) if messages else "Invalid request payload."
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": detail},
    )


def fail_interrupted_imports(session_factory: sessionmaker[Session], started_at: datetime) -> None:
    """Mark sales imports cut off by a restart as failed, so the owner can retry them."""
    try:
        with session_factory() as db:
            import_service.fail_interrupted_imports(db, started_at=started_at)
    except SQLAlchemyError as exc:
        logger.warning(
            "Could not check for interrupted sales imports (%s)", describe_database_error(exc)
        )


def purge_expired_auth_records(
    session_factory: sessionmaker[Session], login_window_seconds: int
) -> None:
    """Delete expired logged-out sessions and failed logins. Render restarts the app often."""
    try:
        with session_factory() as db:
            auth_service.purge_expired_auth_records(db, login_window_seconds=login_window_seconds)
    except auth_service.AuthStorageError:
        # The service already logged the database error. Cleanup can retry on the next write.
        return
    except SQLAlchemyError as exc:
        logger.warning("Could not delete expired auth records (%s)", describe_database_error(exc))


def run_startup_checks(
    session_factory: sessionmaker[Session], started_at: datetime, login_window_seconds: int
) -> None:
    fail_interrupted_imports(session_factory, started_at)
    purge_expired_auth_records(session_factory, login_window_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # In a background thread, so a sleeping database never delays startup.
    check = threading.Thread(
        target=run_startup_checks,
        args=(
            app.state.session_factory,
            datetime.now(UTC),
            app.state.login_window_seconds,
        ),
        daemon=True,
    )
    check.start()
    yield
    # Let the check finish before shutdown, so it never logs after the app has stopped.
    check.join(timeout=CONNECT_TIMEOUT_SECONDS + 1)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(title="powr API", version="0.1.0", lifespan=lifespan)
    if settings.toast_use_recorded_data:
        logger.warning("TOAST_USE_RECORDED_DATA is on: Toast answers come from the recorded week")
    app.state.session_factory = create_session_factory(str(settings.database_url))
    app.state.login_window_seconds = settings.login_lockout_window_seconds
    app.add_exception_handler(
        StarletteHTTPException,
        http_exception_handler,  # type: ignore[arg-type]
    )
    app.add_exception_handler(
        RequestValidationError,
        validation_exception_handler,  # type: ignore[arg-type]
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[REQUEST_ID_HEADER],
    )
    # Added last, so it is outermost: every response, CORS errors included, gets the header.
    app.add_middleware(RequestIdMiddleware)
    if settings.environment in DEPLOYED_ENVIRONMENTS and settings.email_provider == "fake":
        logger.warning("EMAIL_PROVIDER is fake: emails are recorded, not sent")
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(password_reset_router)
    app.include_router(pos_router)
    app.include_router(invites_router)
    app.include_router(access_requests_router)
    app.include_router(public_access_requests_router)
    app.include_router(restaurants_router)
    app.include_router(restaurant_admin_router)
    app.include_router(vendors_router)
    app.include_router(marketplace_router)
    app.include_router(ingredients_router)
    app.include_router(recipes_router)
    app.include_router(forecasting_router)
    app.include_router(usage_router)
    return app


app = create_app()
