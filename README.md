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

This starts PostgreSQL, the forecast worker, the backend on <http://localhost:8000> (API docs at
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
| Demand forecasting: data, model, backtest, runs, demo script | [docs/development/forecasting.md](docs/development/forecasting.md) |
| Model lifecycle spike: promotion gate, saved models, rollback, where the retraining runs | [docs/development/model-lifecycle-spike.md](docs/development/model-lifecycle-spike.md) |
| Ingredient usage: from sales and recipes, the ingredient forecast, coverage, timing | [docs/development/ingredient-usage.md](docs/development/ingredient-usage.md) |
| CI/CD workflows | [docs/development/ci.md](docs/development/ci.md) |
| Branches, commits and pull requests | [docs/development/contributing.md](docs/development/contributing.md) |
| Toast integration and the saved login | [docs/integrations/toast.md](docs/integrations/toast.md) |
| Vendor marketplace data (USDA prices, sample vendors) and rules | [docs/integrations/vendor-marketplace.md](docs/integrations/vendor-marketplace.md) |
| Staging deployment, rollback, release strategy | [docs/operations/deployment.md](docs/operations/deployment.md) |
| Repository layout, architecture rules, AI declarations | [AGENTS.md](AGENTS.md) |
| Everything else in `docs/` | [docs/README.md](docs/README.md) |

## Demand forecasting

powr forecasts how many of each dish will sell on each of the next 14 days, from the sales
imported from the POS (never a hand-made file):

- **Features:** day of week, month and season, US and Florida holidays, the dish's current
  price, sales 1, 7, 14 and 28 days earlier, and the average of the previous 7 and 28 days.
- **Model:** one XGBoost model per menu item, made of three quantile models that give a low
  (P10), likely (P50) and high (P90) quantity. Days 2 to 14 are forecast one at a time, each
  using the previous days' P50 as their recent sales.
- **Holidays:** a dish sees each holiday too rarely to learn it, so the effect of each named
  event (Thanksgiving, Christmas Eve, the week after Christmas, ...) is learned for the whole
  restaurant from earlier years: total sales that day against the usual same weekday. Dish
  forecasts on that day are multiplied by it.
- **New dishes:** with under 8 weeks of sales, a dish gets the average of the same weekday over
  the last 4 weeks instead, flagged low-confidence.
- **Backtest:** at each of 12 weekly points in the past, the models are trained only on earlier
  sales and their next 14 days are compared with what sold, against a seasonal-naive baseline
  (repeat last week). The model must have a lower WAPE (weighted absolute percentage error).
- **Runs:** each run saves its model version, settings, training window and backtest metrics in
  `forecast_runs`, and its forecasts in `dish_forecasts`.

The details, and a demo script that backtests, compares a forecast with actual sales day by day
and saves a run, are in [docs/development/forecasting.md](docs/development/forecasting.md).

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
