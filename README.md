# POWR

[![ci](https://github.com/powr-soen-490/powr/actions/workflows/ci.yml/badge.svg)](https://github.com/powr-soen-490/powr/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/powr-soen-490/powr/branch/master/graph/badge.svg)](https://codecov.io/gh/powr-soen-490/powr)
[![Quality Gate Status](https://sonarcloud.io/api/project_badges/measure?project=powr-soen-490_powr&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=powr-soen-490_powr)

## Project summary

**POWR (Predictive Ordering Waste Reduction)** is a software-only platform for independent
restaurants. It connects to the restaurant's existing POS (Toast first), converts menu-item sales
into ingredient usage through recipes, forecasts ingredient demand, and recommends supplier orders
that the kitchen manager reviews and approves before ordering. Our stakeholder is Mykonos Grill
(Boca Raton, FL).

Stack: React (TypeScript) frontend, FastAPI (Python) backend, PostgreSQL database. The
repository layout, architecture rules and the AI declaration policy are in
[`AGENTS.md`](AGENTS.md); how we use AI is in [`AI_USAGE.md`](AI_USAGE.md).

- **Wiki:** [powr wiki](https://github.com/powr-soen-490/powr/wiki)
- **Project board:** [project board](https://github.com/orgs/powr-soen-490/projects/2)
- **Releases:** [GitHub Releases](https://github.com/powr-soen-490/powr/releases)

## Release demos

| Release | Demo video |
|---|---|
| Release 1 | [Demo](https://drive.google.com/file/d/11hW1dUvXcLXpEnEfL0ujzenk4t9D_0EC/view?usp=sharing) |

## Quick start

With [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed:

```bash
git clone git@github.com:powr-soen-490/powr.git
cd powr
cp .env.example .env
docker compose up --build
```

This starts PostgreSQL, the backend on <http://localhost:8000> (API docs at
<http://localhost:8000/docs>), the frontend on <http://localhost:5173> and pgAdmin on
<http://localhost:5050>. The backend creates the database tables when it starts. Check it with
`curl http://localhost:8000/health`, which answers `{"status": "ok", "database": "ok"}`.

Running without Docker, the prerequisites and troubleshooting are in
[docs/development/setup.md](docs/development/setup.md).

## Documentation

| Topic | Where |
|---|---|
| Local setup (Docker or not), pgAdmin, troubleshooting | [docs/development/setup.md](docs/development/setup.md) |
| Tests and code quality (backend, frontend, e2e) | [docs/development/testing.md](docs/development/testing.md) |
| Mock POS data, the POS credential key, logging, feature flags | [docs/development/configuration.md](docs/development/configuration.md) |
| Forecasting data and the baseline script (`ml/`) | [docs/development/forecasting.md](docs/development/forecasting.md) |
| CI/CD workflows | [docs/development/ci.md](docs/development/ci.md) |
| Branches, commits and pull requests | [docs/development/contributing.md](docs/development/contributing.md) |
| Toast integration and the saved login | [docs/integrations/toast.md](docs/integrations/toast.md) |
| Vendor marketplace data (USDA prices, sample vendors) and rules | [docs/integrations/vendor-marketplace.md](docs/integrations/vendor-marketplace.md) |
| Staging deployment, rollback, release strategy | [docs/operations/deployment.md](docs/operations/deployment.md) |
| Repository layout, architecture rules, AI declarations | [AGENTS.md](AGENTS.md) |
| Everything else in `docs/` | [docs/README.md](docs/README.md) |

## Deployment

Every merge to `master` deploys to staging:

| Component | Host | URL |
|---|---|---|
| Frontend | Vercel | https://powr-rho.vercel.app |
| Backend | Render | https://powr-backend-staging.onrender.com |
| Database | Neon | connection string set only in Render |

The free tiers sleep when idle, so the first request after a pause can take about a minute. Run
`python infra/open_staging.py` to open the staging app, `/health` and the Neon console. Details
are in [docs/operations/deployment.md](docs/operations/deployment.md).
