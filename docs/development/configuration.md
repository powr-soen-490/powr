# Configuration and development tools

Mock POS data, the POS credential key, logging and feature flags. Back to the [README](../../README.md).

## Mock POS data

To test without a POS, generate mock menu items and sales in the same shape the POS adapters
return. Run from `backend/` with the virtual environment active. Generate the menu first; sales
only use that restaurant's menu items:

```bash
python -m app.integrations.pos.mock --restaurant <restaurant-uuid> --type menu
python -m app.integrations.pos.mock --restaurant <restaurant-uuid> --type sales \
  --start 2026-08-01 --end 2026-10-31 --seed 42
```

Files are written to `mock_data/<restaurant-uuid>/` (gitignored; change with `--out-dir`). Every
record has `is_mock: true`, the same `--seed` gives the same data, and the script refuses to run
when `ENVIRONMENT=production`.

Each menu is the real menu of one restaurant from the MIT-licensed
[New York Restaurant Menus and Details](https://www.kaggle.com/datasets/anoopjohny/new-york-restaurant-menus-and-details)
dataset (allmenus.com, 2024). The cleaned extract is `backend/app/integrations/pos/data/mock_menu_items.csv`;
rebuild it with `backend/scripts/build_mock_menu_dataset.py` (steps in its docstring).

## POS credential encryption

POS client secrets and access tokens are stored using AES-256-GCM. Set
`POS_CREDENTIALS_ENCRYPTION_KEY` in the root `.env` (or the deployment environment) to a
base64-encoded, randomly generated 32-byte key. There is no default key: secret reads and
writes fail if the key is missing. Other endpoints and the metadata-only list still work.

Generate a key, then save its output as `POS_CREDENTIALS_ENCRYPTION_KEY` in `.env`:

```bash
python -c "import base64, secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

Keep the key private and persistent across restarts, and use the same key for every backend
instance sharing a database. Replacing it makes existing ciphertext unreadable; retain the
key securely with your database backups. Never commit a real key.


Each restaurant's POS login is saved, encrypted, on its own `pos_connections` row when the owner
connects (`PUT /api/pos/toast/connection`); there is no other way to save one. The access token
only comes from the backend's own Toast login, which saves it encrypted on that restaurant's
connection and reuses it. Reconnecting replaces the login like a fresh connect: it forgets the
old token and clears `needs_reconnect`. Secrets are decrypted only for server-side integrations;
the `GET /api/pos/credentials` responses exclude secrets, tokens and the token's expiry.

`TOAST_SCRIPT_RESTAURANT_ID` (optional) lets the local Toast scripts reuse the saved token of
that restaurant's Toast connection; see
[Recording a new week](../integrations/toast.md#recording-a-new-week).

## Logging

Logging is configured once at startup in `backend/app/core/logging_config.py`. In any module,
create a logger named after the module and use it instead of `print`:

```python
import logging

logger = logging.getLogger(__name__)

logger.info("Imported %d orders for restaurant %s", count, restaurant_id)
```

- Pick the method that matches how important the message is:

  | Method | Use it for |
  |---|---|
  | `logger.debug(...)` | Detail that only helps while developing or debugging |
  | `logger.info(...)` | Normal events worth recording, e.g. a sync finished |
  | `logger.warning(...)` | Something unexpected that the code handled |
  | `logger.error(...)` | A failure; inside an `except` block, use `logger.exception(...)` to include the traceback |

- `LOG_LEVEL` in `.env` controls which messages are printed, without changing any code. Each
  setting prints its own level and everything more important (`DEBUG` < `INFO` < `WARNING` <
  `ERROR`):

  | `LOG_LEVEL` | Printed |
  |---|---|
  | `DEBUG` | debug, info, warning and error messages |
  | `INFO` (default) | info, warning and error messages; debug messages are hidden |
  | `WARNING` | warning and error messages |
  | `ERROR` | error messages only |

  For example, set `LOG_LEVEL=DEBUG` while tracking down a bug to see every detail, then
  restart the backend for the change to take effect.
- **Never log secrets**: passwords, API keys, OAuth tokens or `DATABASE_URL`. Customer
  personal data must not be logged either.

## Feature flags

POWR uses [Flagsmith](https://www.flagsmith.com/) for feature flags in both the React
frontend and FastAPI backend. Create separate Flagsmith environments for development,
staging, and production so each deployment uses its own keys and flag values.

Create these Boolean feature flags in the Flagsmith project, then set their values in each
environment:

| Flag | Page |
|---|---|
| `page_home` | Home |
| `page_recommended_orders` | Recommended Orders |
| `page_forecast` | Forecast |
| `page_menu_mapping` | Menu Mapping |
| `page_inventory` | Inventory & Vendors |
| `page_settings` | Settings |

Keep unfinished pages **off in the Staging environment**. The frontend removes disabled
pages from the sidebar and prevents dashboard links from opening them. Pages default to
off in production if no client-side key is configured; the local frontend defaults them
on in development when no key is present. A missing or unavailable backend flag service
fails closed: guarded endpoints return `503`, and disabled features return `404`.

Add the keys for the matching Flagsmith environment to the root `.env` file:

```dotenv
# Server-side SDK key; keep secret and never expose it to Vite.
FLAGSMITH_SERVER_SIDE_KEY=your-server-side-environment-key
# Client-side environment key; this is public and is embedded in the frontend.
FLAGSMITH_ENVIRONMENT_KEY=your-client-side-environment-key
```

`docker compose` passes both keys to their respective apps. Vite reads the root `.env`
when run directly from `frontend/`; for a deployed frontend, configure
`FLAGSMITH_ENVIRONMENT_KEY` (and optionally `VITE_FLAGSMITH_API_URL`) at build time.
The Flagsmith client key is public; do not put the server-side key in Vercel.
The backend accepts `FLAGSMITH_API_URL` to use a self-hosted Flagsmith API. The client
environment key is public; do not use the backend server-side key in frontend settings.

The app already uses `page_*` flags to control its pages. For a new frontend component,
use the Flagsmith React SDK:

```tsx
const flags = useFlags(['page_inventory'])
if (!flags.page_inventory?.enabled) return null
```

For backend endpoints, apply the shared route dependency so disabled pages cannot reach
their API:

```python
@router.get("/inventory", dependencies=[Depends(require_feature("page_inventory"))])
def get_inventory() -> InventoryResponse:
    ...
```

Import `useFlags` from `@flagsmith/flagsmith/react` and `require_feature` from
`app.core.feature_flags`. Keep frontend and backend flag names aligned with the Flagsmith
environment, and turn on a staging flag only after its page and API are ready to demo.
