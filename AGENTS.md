<!-- Source-File AI Declaration -->
<!-- AI contribution: 50% or more AI-generated -->

# Repository Instructions

The single source of the project rules for every contributor and AI agent. `CLAUDE.md` only
imports this file.

## Project

Ingredient demand forecasting for independent restaurants. powr imports sales from the
restaurant's POS (Toast first), converts menu-item sales into ingredient usage through recipes,
forecasts demand, and recommends supplier orders that the kitchen manager reviews and approves.

- Backend: Python 3.12, FastAPI, synchronous SQLAlchemy 2.0, PostgreSQL 16
- Frontend: React + TypeScript (Vite)
- Tooling: Ruff (lint + format), mypy (strict), pytest, Vitest, Playwright, GitHub Actions

Setup and run instructions: `README.md` and `docs/development/`.

## Repository layout

```
backend/
  app/
    main.py            FastAPI application entry point (uvicorn app.main:app)
    core/              settings, database, auth dependencies, security, logging
    api/               routers without a module of their own: auth.py, health.py, and pos/
                       (credentials, toast, toast_connection, toast_import)
    schemas/           Pydantic request and response models, one file per area
    integrations/      provider-independent contracts with external systems
      pos/             PosAdapter interface and internal POS models; <provider>/ per POS
      email/           EmailSender interface, the Resend sender and a fake that records emails
    modules/           one package per business area: its service module(s), repository
                       module(s) and, for newer modules, their own router.py
      auth/            sign-up (the user only, no restaurant), login, the session's current
                       restaurant (none, or one of the user's memberships)
      invites/         kitchen-manager invites for new and existing accounts (router,
                       service, repository)
      access_requests/ the powr team approves everyone who joins: owner invites, approve,
                       decline, resend (router, service, repository)
      pos/             each restaurant's POS connections (one per provider, with their
                       encrypted login), Toast token reuse, sales import: credential_service
                       (stored logins), connection_service (connect Toast), sales_service,
                       import_service, transport (how requests reach Toast)
      restaurants/     create and list the user's restaurants; the current restaurant's
                       details, address, members and archiving (router, service, repository)
      email/           send_email(to, template, data) and the email templates (templates/<name>/)
      marketplace/     vendor marketplace: browse, compare, add to my vendors, price changes
                       (docs/integrations/vendor-marketplace.md)
      forecasting/     demand forecasting: per-dish XGBoost models, features, holiday effects,
                       backtest, saved forecast runs, the promotion gate and rollback
                       (docs/development/forecasting.md)
      usage/           ingredient usage: dish sales and dish forecasts turned into daily ingredient
                       quantities, recipe coverage (docs/development/ingredient-usage.md)
  db/                  SQL schema scripts, applied in name order on every start (safe to repeat)
  dev_data/            recorded Toast week for TOAST_USE_RECORDED_DATA
  scripts/             Toast pull/recording scripts, mock menu builder
  tests/               unit/ (no database) and integration/ (real PostgreSQL), each with a
                       conftest.py for its shared fixtures
frontend/src/          api/ (client.ts + one file per area), pages/, components/, layout/,
                       lib/, styles/; tests next to their code
e2e/                   Playwright tests and their package.json
infra/                 deployment config (render.yaml), open_staging.py
docs/                  development/, integrations/, operations/, design/, legal/, retrospectives/
.github/               workflows/ (one ci.yml for every check), scripts/, issue templates,
                       release-please/, codecov.yml, commitlint.json
docker-compose.yml     local PostgreSQL, pgAdmin, backend and frontend
```

## Architecture rules

- Modular monolith: one deployable backend, organised by business area under `app/modules/`.
- Layers: router -> service module -> repository module. A module with one of each names them
  `service.py` and `repository.py`; once it grows, split it by area into `<area>_service.py`
  and `<area>_repository.py` (e.g. `pos/credential_service.py`) rather than growing one file
  past the 500-line limit. Routers hold no business logic or SQL; services never import FastAPI.
- Modules call each other only through services, never another module's repository.
- Every restaurant-owned table has a `restaurant_id`, and every query filters by it.
- Endpoints on restaurant data take `CurrentUserDep`/`OwnerDep` (`app/core/auth.py`), which
  refuse a session with no current restaurant (403); endpoints on the account itself take
  `SignedInUserDep`. Memberships and roles are read from the database on every request.
- powr team pages take `PlatformAdminDep`, which answers 404 to everyone else.
  `backend/scripts/set_platform_admin.py` grants the flag; the app never does.
- Archiving a restaurant sets `archived_at` and never deletes. An archived restaurant is never
  a current restaurant, and queries that pick, list or join restaurants leave it out.
- Phone numbers and addresses never appear in logs or error messages. Log database errors
  with `describe_database_error` (`app/core/logging_config.py`), not their full message.
- Toast: never log in per request; reuse the saved token. The rules are in
  `docs/integrations/toast.md`, section "Toast Logins and the Saved Token".
- Raw POS payloads never leave `integrations/pos/<provider>/`; adapters return the internal
  models in `integrations/pos/models.py`.
- Configuration comes from environment variables only. Never commit `.env` or secrets.
- Timestamps are timezone-aware (UTC); money and quantities use `Decimal`/`NUMERIC`, never floats.
- Primary keys are UUIDs.

## Commands

From `backend/`:

```
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
mypy
pytest
```

From `frontend/`: `npm ci`, `npm run lint`, `npm run format:check` (`npm run format` fixes it),
`npx tsc -b`, `npm test`. From `e2e/`: `npm ci`, `npm run lint`, `npm run format:check`,
`npm test`. From the root: `python .github/scripts/check_headers.py`.

## Conventions

- Code-quality limits: cyclomatic complexity <= 15 everywhere; <= 50 statements per function in
  the backend (Ruff) and <= 150 lines per function outside tests in the frontend (ESLint, which
  counts JSX markup lines). Keep files under 500 lines. Prettier formats the frontend.
- Branches: `<type>/<issue-number>-<short-description>`, e.g. `feat/8-project-structure`.
- Commits: Conventional Commits (`feat(backend): ...`, `fix: ...`); releases depend on it.
- Default branch is `master`; all changes go through a reviewed pull request.
- Every applicable source file carries a Source-File AI Declaration (next section).

## Source-File AI Declaration

Every AI agent must maintain an AI-contribution declaration in each applicable source file to which it adds substantive content. Treat this as a completion requirement: work is not finished until every applicable file created or substantively modified by the agent has a valid declaration.

### Applicable source files

This policy covers hand-maintained files containing application code, tests, scripts, database definitions or migrations, infrastructure-as-code, Dockerfiles, CI workflows, and executable configuration.

It does not cover prose documentation, licenses, dependency lockfiles, generated or vendored files, binaries, or pure data fixtures. A format that has no legal comment syntax, such as strict JSON, is exempt because adding a comment would invalidate it. Do not simulate a declaration with a data property. When a comment-capable generator or template produces an exempt file, apply the declaration to the generator or template.

An entirely empty source file may remain declaration-free. Add a declaration when an AI first adds substantive content. Do not backfill declarations into unrelated untouched files.

### Required form

Use exactly two required consecutive comment lines in the file's native comment syntax. An optional human-authored baseline may immediately follow them:

```text
<comment> Source-File AI Declaration
<comment> AI contribution: <AI level>
<comment> Human-authored baseline: <human level>; human-authors: <names>
```

`<AI level>` must be exactly one of:

- `No substantial AI-generated code`
- `Below 50% AI-generated`
- `50% or more AI-generated`

When a human-authored baseline is present, `<human level>` must be exactly one of:

- `No substantial human-written code`
- `Below 50% human-written`
- `50% or more human-written`

For example, in Python:

```python
# Source-File AI Declaration
# AI contribution: Below 50% AI-generated
# Human-authored baseline: 50% or more human-written; human-authors: Jane Doe
```

Place the declaration at the first legal comment location, after any required shebang, encoding marker, or language directive. Maintain one AI declaration and at most one human-authored baseline per file.

### Human-authored baseline

A human-authored baseline is optional. It records the human-written share at the time the baseline was introduced, so most AI-generated files need no baseline and no human action.

An AI may add or change a baseline only when a human explicitly identifies the file, the human level, and the actual human authors. List multiple authors with commas. During routine work, preserve the baseline and update only the AI-contribution line.

When no baseline or explicit human statement exists, treat human authorship as unknown. Git authors, committers, blame, signatures, reviews, writing style, and AI-detection tools are not proof that a human originated the content. Missing or uncertain evidence requires the higher AI-contribution level.

A baseline does not block later work. If a task changes the file's AI-contribution band, tell the user the previous and resulting bands and confirm that the human-authored baseline was preserved.

### Classification

Classify substantive content generated by any AI across the entire resulting file, not only the latest diff or the current agent's work:

- Use `No substantial AI-generated code` when no substantive AI-authored code remains, such as after a purely mechanical edit or when applying human-authored content verbatim.
- Use `Below 50% AI-generated` when substantive AI-authored content remains but makes up less than half of the file.
- Use `50% or more AI-generated` when AI-authored content makes up at least half of the file. A new or formerly empty file populated by an AI belongs at this level unless the agent can establish that most substantive content was supplied by a human.

Substantive content includes program logic, tests, queries, schema definitions, infrastructure behavior, and executable configuration. Whitespace-only edits and purely mechanical formatting are not substantive.

When authorship or a boundary is uncertain, choose the higher level. Preserve a credible existing declaration, raise its level when the resulting file requires it, and never lower it without explicit human confirmation.

### Completion audit

Before finishing a task:

1. Review every file created or changed during the task.
2. Identify each applicable source file receiving substantive AI-authored content.
3. Add or update its declaration using the exact form and appropriate level above.
4. Preserve every human-authored baseline unless a human explicitly authorized its exact replacement.
5. Report each AI-contribution band changed during the task and confirm that its human-authored baseline was preserved.
6. Confirm that empty files remain untouched unless the task requires content and that commentless formats remain syntactically valid.

### Terms

The vocabulary used in this section.

**Applicable source file**:
A hand-maintained, comment-capable file containing code or executable behavior and therefore subject to the repository's declaration policy.
_Avoid_: Any file, text file

**Source-File AI Declaration**:
The required two-line comment near the beginning of an applicable source file that states its current AI-contribution level, optionally followed by a human-authored baseline.
_Avoid_: AI notice, attribution header

**Human-authored baseline**:
An optional human-authorized record of the human-written share and its actual authors when the baseline was introduced.
_Avoid_: Human detection, Git authorship

**Substantive AI contribution**:
AI-authored content that affects program logic, tests, queries, schemas, infrastructure behavior, or executable configuration rather than only formatting or whitespace.
_Avoid_: AI edit, automated change

**AI-contribution level**:
One of the three approved descriptions of how much substantive content in the resulting file was generated by any AI.
_Avoid_: AI score, authorship percentage
