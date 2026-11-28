# powr

Ingredient demand forecasting for independent restaurants. powr imports sales from the
restaurant's POS (Toast first), converts menu-item sales into ingredient usage through recipes,
forecasts demand, and recommends supplier orders that the kitchen manager reviews and approves.

## Stack

- Backend: Python 3.12, FastAPI, synchronous SQLAlchemy 2.0, PostgreSQL 16
- Frontend: React + TypeScript (Vite)
- Tooling: Ruff (lint + format), mypy (strict), pytest, Playwright, GitHub Actions

## Repository layout

```
backend/
  app/
    main.py            FastAPI application entry point (uvicorn app.main:app)
    core/              settings, database, logging; shared by all modules
    api/               top-level router and app-wide endpoints (health)
    integrations/      provider-independent contracts with external systems
      pos/             PosAdapter interface and internal POS models; <provider>/ per POS
    modules/           one package per business area
      pos/             POS sync and POS credentials
      forecasting/     demand forecasting and order recommendations
  db/                  legacy SQL init script, to be replaced by Alembic migrations
  dev_data/            recorded Toast week for TOAST_USE_RECORDED_DATA
  scripts/             Toast pull/recording scripts, mock menu builder
  tests/               unit/ (no database) and integration/ (real PostgreSQL)
frontend/              React + TypeScript app (tests next to their code in src/)
e2e/                   Playwright tests and their package.json
infra/                 deployment config (render.yaml)
docs/                  integrations/, operations/, design/, legal/
.github/scripts/       CI tooling (check_headers.py, report_vulnerabilities.py)
docker-compose.yml     local PostgreSQL + backend
```

Setup and run instructions are in `README.md`.

## Architecture rules

- Modular monolith: one deployable backend, organised by business area under `app/modules/`.
- Inside a module: `router.py` -> `service.py` -> `repository.py` -> `models.py`. Routers hold no
  business logic or SQL; services never import FastAPI.
- Modules call each other only through services, never another module's repository or models.
- Every restaurant-owned table has a `restaurant_id`, and every query filters by it.
- Toast calls reuse the saved access token; never log in per request. Build adapters with
  `saved_toast_adapter` (`modules/pos/toast_tokens.py`) and call `authenticate()`/`ensure_token()`,
  never `login()`. Toast recommends at most 2 logins per hour (a recommendation, not an automatic
  block; Toast may cut off API access if it is ignored). Develop with
  `TOAST_USE_RECORDED_DATA=true` (no real logins). See `docs/integrations/toast.md`.
- Raw POS payloads never leave `integrations/pos/<provider>/`; adapters return the internal
  models in `integrations/pos/models.py`.
- Configuration comes from environment variables only. Never commit `.env` or secrets.
- Timestamps are timezone-aware (UTC); money and quantities use `Decimal`/`NUMERIC`, never floats.
- Primary keys are UUIDs.

## Commands (run from `backend/`)

```
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
mypy
pytest
python
```

## Conventions

- Every applicable source file starts with the Source-File AI Declaration defined in
  `AGENTS.md` (the single source for this rule), in the language's comment syntax:
  ```
  # Source-File AI Declaration
  # AI contribution: 50% or more AI-generated
  ```
  The AI level is exactly one of `No substantial AI-generated code`, `Below 50% AI-generated`,
  `50% or more AI-generated`. An optional third line records a human-authored baseline; see
  `AGENTS.md` for when to use it and which files are exempt. Update the AI level when a change
  shifts the balance. CI checks every file with `python .github/scripts/check_headers.py`.
- Code-quality limits (enforced by Ruff): cyclomatic complexity <= 15, <= 50 statements per
  function. Keep files under 500 lines.
- Branches: `<type>/<issue-number>-<short-description>`, e.g. `feat/8-project-structure`.
- Commits: Conventional Commits (`feat(backend): ...`, `fix: ...`); releases depend on it.
- Default branch is `master`; all changes go through a reviewed pull request.
