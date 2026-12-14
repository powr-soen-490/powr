# Tests and code quality

How to run the end-to-end, frontend and backend tests and checks locally. CI runs the same ones (see [ci.md](ci.md)). Back to the [README](../../README.md).

## E2E Tests
To run the end-to-end tests, from the `e2e/` directory (the first three commands are needed once):
```bash
npm ci
npm ci --prefix ../frontend
npx playwright install --with-deps chromium
npm test
```
Before running them, start PostgreSQL (`docker compose up`, or your local PostgreSQL) and
activate `backend/.venv` in the same terminal; Docker users need it too (see
[Backend tests](#backend-tests-and-code-quality)).

Playwright starts its own frontend (<http://localhost:5174>) and backend
(<http://localhost:8001>), separate from the ones you run by hand. That backend uses its own
database, `powr_dev_e2e`, which is wiped and recreated at the start of every run, so tests always
start from the same empty state and never touch your `powr_dev` data. Creating it needs the
`CREATEDB` permission (see [Option B](setup.md#option-b-directly-on-your-machine); Docker's user already
has it).

The e2e files have the same checks as the frontend: `npm run lint` (ESLint, including the
function length and complexity limits) and `npm run format:check` (Prettier; `npm run format`
fixes it). CI runs both.

## Frontend Tests and code quality
Run from `frontend/` after `npm ci`. CI runs the same checks.

| Command | What it does |
|---|---|
| `npm test` | Runs the unit tests |
| `npm run lint` | Lints with ESLint, including the function length and complexity limits |
| `npm run format:check` | Checks formatting with Prettier (`npm run format` fixes it) |
| `npx tsc -b` | Type checks |

## Backend Tests and code quality

Run from `backend/` with the virtual environment active. CI runs the same checks, so a pull
request passes CI if they pass locally.

Tests run on your machine even if you use Docker: the Docker image does not include the test
tools. So create the virtual environment once (step 1 of
[Option B](setup.md#option-b-directly-on-your-machine)); with Docker, that is the only Option B step you
need.

| Command | What it does |
|---|---|
| `pytest` | Runs all tests |
| `ruff check .` | Lints for bugs, unused code, import order and complexity limits |
| `ruff format --check .` | Checks formatting (`ruff format .` fixes it) |
| `mypy` | Checks type hints in strict mode |
| `python ../.github/scripts/check_headers.py` | Checks the Source-File AI Declaration of every applicable file (see [`AGENTS.md`](../../AGENTS.md)) |

Tests are split into `tests/unit/` (no database needed) and `tests/integration/` (real
PostgreSQL). Each integration test creates its own empty database and deletes it afterwards,
so your `powr_dev` data is never touched. They are **skipped** unless `DATABASE_URL` is set in
your shell and its user has `CREATEDB` (Docker's user does; for Option B, see step 2). With
Docker, keep `docker compose up` running so the database is reachable on `localhost:5432`:

```bash
DATABASE_URL=postgresql://powr_user:powr_password@localhost:5432/powr_dev pytest
```

### Updating backend dependency locks

The `requirements.in` and `requirements-dev.in` files are the hand-maintained dependency inputs.
The corresponding `.txt` files are pinned, hash-verified locks used by Docker and CI. After
changing an input, regenerate both locks from `backend/` with `uv`. The universal locks include
platform markers for Windows and Linux:

```bash
uv pip compile --python-version 3.12 --universal --generate-hashes -o requirements.txt requirements.in
uv pip compile --python-version 3.12 --universal --generate-hashes -o requirements-dev.txt requirements-dev.in
```
