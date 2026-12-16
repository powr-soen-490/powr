# Setting up powr locally

How to run powr on your own machine, with Docker or without, and how to fix the usual problems. Back to the [README](../../README.md).

Commands assume macOS or Linux; Windows differences are noted.

## 1. Prerequisites

| Tool | Version | Check with | Needed for |
|---|---|---|---|
| Git | any | `git --version` | everything |
| Python | 3.12 | `python3.12 --version` | running the backend without Docker, tests, linting |
| Node.js | 22 | `node --version` | running the frontend without Docker, frontend and e2e tests |
| Docker Desktop | any recent | `docker --version` | running with Docker |
| PostgreSQL | 16 | `psql --version` | running the backend without Docker |

On macOS with Homebrew: `brew install python@3.12 postgresql@16`. Docker Desktop is available
from [docker.com](https://www.docker.com/products/docker-desktop/).

## 2. Get the code and create your `.env`

```bash
git clone git@github.com:powr-soen-490/powr.git
cd powr
cp .env.example .env
```

`.env` holds your local settings and is never committed. The defaults work as-is; every
variable is explained in [`.env.example`](../../.env.example).

## 3. Run the backend

Choose one of the two options.

### Option A: with Docker

From the repository root:

```bash
docker compose up --build
```

This starts PostgreSQL on port 5432, the backend on port 8000, the frontend on port 5173,
and pgAdmin on port 5050,
reloading when you edit code. Stop with `Ctrl+C`, then `docker compose down`. To reset the
database completely (deletes all local data), run `docker compose down -v`. After changing
frontend dependencies, run `docker compose up --build -V` so the container reinstalls them.

The backend container applies the scripts in `backend/db/` every time it starts (they only add
what is missing and keep your data), so after pulling a new file there, restart it with
`docker compose restart backend`.

### Option B: directly on your machine

This is also the setup needed to run tests, linting and type checks locally.

1. Create a virtual environment and install dependencies:

   ```bash
   cd backend
   python3.12 -m venv .venv
   source .venv/bin/activate          # Windows: .venv\Scripts\activate
   pip install -r requirements-dev.txt
   ```

   Your prompt now starts with `(.venv)`. **Run `source .venv/bin/activate` again in every
   new terminal** before using `uvicorn`, `pytest`, `ruff` or `mypy`.

2. Start PostgreSQL (`brew services start postgresql@16` on macOS), then create the user and
   database that `.env` expects:

   ```bash
   psql -h localhost -d postgres -c "CREATE USER powr_user WITH PASSWORD 'powr_password' CREATEDB;"
   psql -h localhost -d postgres -c "CREATE DATABASE powr_dev OWNER powr_user;"
   ```

   `CREATEDB` lets the tests create their own databases: without it the integration tests are
   skipped and the end-to-end tests cannot start.

   If `psql` asks for a password you don't know, see [Troubleshooting](#troubleshooting).

3. Create the app's tables in `powr_dev`. Run this from `backend/`, with the virtual
   environment active:

   ```bash
   python -m app.core.database up
   ```

   It prints `Database migrated up.` Run it again whenever you pull a new file in
   `backend/db/`; it only adds what is missing and keeps your data.

4. Start the backend from `backend/`, with the virtual environment active:

   ```bash
   uvicorn app.main:app --reload --no-proxy-headers
   ```

   It reads its settings from the `.env` file in the repository root.

5. In another terminal, start the frontend:

   ```bash
   cd frontend
   npm ci
   npm run dev
   ```

## 4. Verify it works

With the backend running, open a second terminal:

```bash
curl http://localhost:8000/health
```

The expected response is `{"status": "ok", "database": "ok"}`. If you get
`{"status": "degraded", "database": "unavailable"}` (HTTP 503), the backend is running but
cannot reach PostgreSQL; see [Troubleshooting](#troubleshooting).

Interactive API documentation is at <http://localhost:8000/docs>, and the frontend is at
<http://localhost:5173>.


## Accessing PostgreSQL with pgAdmin (Docker)

pgAdmin provides a web-based interface for managing the PostgreSQL database, browsing tables, inspecting records, and executing SQL queries.

### 1. Access pgAdmin

Start the Docker containers if they are not already running:

```bash
docker compose up -d
```

Open <http://localhost:5050> in your browser.

Log in using the default credentials:

- **Email:** `admin@admin.com`
- **Password:** `admin`

These credentials can be overridden using `PGADMIN_EMAIL` and `PGADMIN_PASSWORD` in your `.env` file.

### 2. Connect to PostgreSQL

1. Right-click **Servers** in the pgAdmin sidebar.
2. Select **Register → Server**.
3. Under the **General** tab, enter a name (e.g., `POWR Development`).
4. Under the **Connection** tab, enter:

   | Field | Value |
   |---|---|
   | Host name/address | `db` |
   | Port | `5432` |
   | Maintenance database | `powr_dev` |
   | Username | `powr_user` |
   | Password | `powr_password` |

5. Click **Save**.

**Important:** Use `db` as the hostname, not `localhost` or `127.0.0.1`. Since pgAdmin runs inside Docker, it connects to PostgreSQL through the internal Docker Compose network using the `db` service name.

The database credentials shown above are defaults. If you modified `POSTGRES_USER`, `POSTGRES_PASSWORD`, or `POSTGRES_DB` in `.env`, use those values instead.

Once connected, you can browse the database under **Servers → POWR Development → Databases → powr_dev → Schemas → public → Tables**.

## Troubleshooting

**`command not found: uvicorn` (or `pytest`, `ruff`, `mypy`)**
The virtual environment is not active. From `backend/`, run `source .venv/bin/activate`. If
`.venv` does not exist yet, follow Option B, step 1.

**`/health` returns 503 with `"database": "unavailable"`**
PostgreSQL is not reachable with the credentials in `DATABASE_URL`. The backend terminal logs
the exact reason. Check that PostgreSQL is running (`pg_isready -h localhost`) and that the
user and database from Option B, step 2 exist.

**`psql` asks for a password you don't know (Option B, step 2)**

By default `psql` logs in with your computer's username. Some PostgreSQL installers (such as
the official EnterpriseDB one) only create a user named `postgres`, protected by the password
chosen during installation.

1. **If you remember that password**, add `-U postgres` to the commands and enter it when
   asked:

   ```bash
   psql -h localhost -U postgres -d postgres -c "CREATE USER powr_user WITH PASSWORD 'powr_password' CREATEDB;"
   psql -h localhost -U postgres -d postgres -c "CREATE DATABASE powr_dev OWNER powr_user;"
   ```

2. **If you don't remember it**, create a separate PostgreSQL just for powr on port 5433. This
   needs Homebrew's PostgreSQL (`brew install postgresql@16`) and leaves your existing
   installation untouched.

   1. Set up the database folder (one time only):

      ```bash
      export LC_ALL=en_US.UTF-8
      PG="$(brew --prefix postgresql@16)/bin"
      $PG/initdb -D ~/.local/share/powr-postgres -U postgres --auth-local=trust --auth-host=scram-sha-256
      ```

   2. Start it:

      ```bash
      $PG/pg_ctl -D ~/.local/share/powr-postgres -o "-p 5433" -l ~/.local/share/powr-postgres/server.log start
      ```

   3. Create the powr user and database (no password needed here):

      ```bash
      $PG/psql -p 5433 -U postgres -d postgres -c "CREATE USER powr_user WITH PASSWORD 'powr_password' CREATEDB;"
      $PG/psql -p 5433 -U postgres -d postgres -c "CREATE DATABASE powr_dev OWNER powr_user;"
      ```

   4. In your `.env`, change the port in `DATABASE_URL` from `5432` to `5433`:

      ```
      DATABASE_URL=postgresql://powr_user:powr_password@localhost:5433/powr_dev
      ```

   5. Continue with Option B, step 3.

   This PostgreSQL does not start automatically after a reboot. Start it again with step 2
   (in a new terminal, run the `export` and `PG=` lines from step 1 first), and stop it with
   `$PG/pg_ctl -D ~/.local/share/powr-postgres stop`.

**`ValidationError` mentioning `database_url` on startup**
`DATABASE_URL` is missing or not a PostgreSQL URL. Check that `.env` exists in the repository
root (step 2) and that the value starts with `postgresql://`.

**Docker: `port is already allocated` for 5432**
Another PostgreSQL is already running on your machine. Either stop it
(`brew services stop postgresql@16`), or set `POSTGRES_PORT=5433` in `.env` and change the
port in `DATABASE_URL` to `5433`.

**Docker: new tables or schema changes from `backend/db/` are missing**
The backend applies those scripts when it starts. Restart it with
`docker compose restart backend`, keeping your data. Only if you want a completely fresh
database, run `docker compose down -v` (deletes all local data), then `docker compose up` again.
