# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""The saved Toast login: every Toast client the app builds reuses the token saved on the
restaurant's own Toast connection in pos_connections.

Toast asks for at most two logins per hour, so imports, the menu endpoint and anything else
that calls Toast must build their adapter with ``saved_toast_adapter`` instead of creating
a ToastAdapter or ToastClient themselves. See docs/integrations/toast.md.

A token is only ever read, saved or dropped on the connection of the restaurant it was made
for: every store is bound to one restaurant and one client ID.
"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import create_session_factory
from app.integrations.pos.toast.adapter import ToastAdapter
from app.integrations.pos.toast.client import ToastCredentials
from app.integrations.pos.toast.token_store import MemoryTokenStore, ToastToken, ToastTokenStore
from app.modules.pos import credential_service, transport

logger = logging.getLogger(__name__)


class SavedToastTokenStore:
    """Keeps the Toast token of one client ID on one restaurant's Toast connection.

    Saving commits ``db``, so callers only make Toast requests while ``db`` has no unsaved
    changes (the import saves each day after fetching it). A token that cannot be saved is
    logged and still used: it only costs a login later.
    """

    def __init__(
        self, db: Session, *, restaurant_id: UUID, client_id: str, token: ToastToken | None
    ) -> None:
        self._db = db
        self._restaurant_id = restaurant_id
        self._client_id = client_id
        self._token = token
        self._loaded = False

    def load(self) -> ToastToken | None:
        """The latest saved token. The first call returns the token read with the login; later
        calls (when the client's token has expired or Toast rejected it) read the database
        again, so a token another import or request of the restaurant saved meanwhile is
        reused instead of logging in again."""
        if not self._loaded:
            self._loaded = True
            return self._token
        try:
            saved = credential_service.get_saved_login(
                self._db, self._restaurant_id, credential_service.TOAST
            )
        except credential_service.ConnectionStorageError:
            logger.warning("Could not read the saved Toast access token; using the one in memory")
            return self._token
        if saved is None or saved.client_id != self._client_id or saved.needs_reconnect:
            # Reconnected, disconnected, archived or rejected meanwhile: nothing to reuse.
            return None
        self._token = _saved_token(saved)
        return self._token

    def save(self, token: ToastToken) -> None:
        self._token = token
        try:
            saved = credential_service.save_access_token(
                self._db,
                restaurant_id=self._restaurant_id,
                provider=credential_service.TOAST,
                client_id=self._client_id,
                access_token=token.access_token,
                expires_at=token.expires_at,
            )
        except credential_service.ConnectionStorageError:
            logger.warning("Could not save the Toast access token; the next request logs in")
            return
        if not saved:
            logger.info("Toast was reconnected or disconnected; not saving the old login's token")

    def credentials_rejected(self) -> None:
        self._token = None
        try:
            marked = credential_service.mark_needs_reconnect(
                self._db,
                restaurant_id=self._restaurant_id,
                provider=credential_service.TOAST,
                client_id=self._client_id,
            )
        except credential_service.ConnectionStorageError:
            logger.warning("Could not mark the Toast connection as needing a reconnect")
            return
        if marked:
            logger.warning(
                "Toast rejected the saved client ID or secret of restaurant %s; it needs a "
                "reconnect",
                self._restaurant_id,
            )


def saved_toast_adapter(
    db: Session, login: credential_service.SavedLogin, *, currency: str
) -> ToastAdapter:
    """A ToastAdapter for the login's connection that starts from its saved token and saves
    every new one on that connection."""
    return ToastAdapter(
        login.connection,
        ToastCredentials(client_id=login.client_id, client_secret=login.client_secret),
        currency=currency,
        base_url=get_settings().toast_api_base_url,
        transport=transport.toast_transport(),
        token_store=SavedToastTokenStore(
            db,
            restaurant_id=login.connection.restaurant_id,
            client_id=login.client_id,
            token=_saved_token(login),
        ),
    )


class ToastNotConnectedError(Exception):
    """The restaurant has no Toast connection, or it was archived."""


class ToastLoginRejectedError(Exception):
    """Toast already rejected the saved login; the owner must reconnect."""


def connected_toast_adapter(db: Session, restaurant_id: UUID, *, currency: str) -> ToastAdapter:
    """The restaurant's ToastAdapter, built from its own saved connection and login.

    Raises ToastNotConnectedError when the restaurant isn't connected to Toast (or was
    archived), and ToastLoginRejectedError when Toast already rejected the saved login: asking
    again would only waste one of the logins Toast allows per hour. Database failures
    propagate as credential_service.ConnectionStorageError.
    """
    login = credential_service.get_saved_login(db, restaurant_id, credential_service.TOAST)
    if login is None:
        raise ToastNotConnectedError
    if login.needs_reconnect:
        raise ToastLoginRejectedError
    return saved_toast_adapter(db, login, currency=currency)


@contextmanager
def script_token_store(client_id: str, restaurant_id: UUID | None) -> Iterator[ToastTokenStore]:
    """For developer scripts that log in with the .env credentials.

    ``restaurant_id`` is the restaurant in the local app the script acts for
    (TOAST_SCRIPT_RESTAURANT_ID). When that restaurant is connected with the same client ID,
    the script reuses its saved token and saves any new one back, so running a script costs no
    extra login. Otherwise (no restaurant given, another client ID, the restaurant not
    connected or archived, or no database running) the token is only kept in memory and the
    script logs in once.
    """
    if restaurant_id is None:
        yield MemoryTokenStore()
        return
    sessions = create_session_factory(str(get_settings().database_url))
    try:
        with sessions() as db:
            yield _script_store(db, client_id, restaurant_id)
    finally:
        engine = sessions.kw["bind"]
        engine.dispose()


def _script_store(db: Session, client_id: str, restaurant_id: UUID) -> ToastTokenStore:
    try:
        saved = credential_service.get_saved_login(db, restaurant_id, credential_service.TOAST)
    except credential_service.ConnectionStorageError:
        logger.warning("Could not read the app's saved Toast login; the script logs in itself")
        return MemoryTokenStore()
    if saved is None or saved.client_id != client_id:
        return MemoryTokenStore()
    return SavedToastTokenStore(
        db, restaurant_id=restaurant_id, client_id=client_id, token=_saved_token(saved)
    )


def _saved_token(login: credential_service.SavedLogin) -> ToastToken | None:
    if login.access_token is None:
        return None
    return ToastToken(access_token=login.access_token, expires_at=login.expires_at)
