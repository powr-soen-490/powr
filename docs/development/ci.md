# CI/CD pipeline

What each GitHub Actions workflow does. Back to the [README](../../README.md).

## `ci` workflow ([ci.yml](../../.github/workflows/ci.yml))

Runs on every pull request and every push to `master`. A failing job blocks merging.

| Job | What it does |
|---|---|
| `lint` | Backend: Ruff (lint and format), mypy, and the Source-File AI Declaration check. Frontend: ESLint, Prettier format check and type check. E2E tests: ESLint and Prettier format check |
| `frontend-tests` | Frontend unit tests (Vitest), with coverage sent to Codecov |
| `backend-tests` | Backend unit and integration tests (pytest) with a PostgreSQL service, with coverage sent to Codecov |
| `e2e-tests` | End-to-end tests: starts an empty PostgreSQL, then Playwright starts the backend and frontend exactly as it does locally |
| `commitlint` | Pull requests only: checks every commit message against [.github/commitlint.json](../../.github/commitlint.json) |

npm and pip dependencies are cached. Node and Python versions are set once, in the workflow's `env`.

## `release` workflow ([release.yml](../../.github/workflows/release.yml))

On every push to `master`, [release-please](https://github.com/googleapis/release-please) reads the
[Conventional Commits](https://www.conventionalcommits.org/) since the last release and keeps a release PR
up to date with the new version (semantic versioning) and `CHANGELOG.md`. Merging that PR tags the commit
and publishes the GitHub Release.

`fix:` bumps the patch version, `feat:` the minor, and `feat!:` or `BREAKING CHANGE:` the major.

## `deploy-staging` workflow ([deploy-staging.yml](../../.github/workflows/deploy-staging.yml))

Runs after `ci` passes on `master`. Waits until the staging backend's `/health` reports the merged commit,
smoke-tests the backend and frontend, and records the deployment in the matching GitHub Release.

## `dependency-scan` workflow ([dependency-scan.yml](../../.github/workflows/dependency-scan.yml))

Checks dependencies for known vulnerabilities with `pip-audit` (`backend/requirements-dev.txt`, including
transitive packages) and `npm audit` (`frontend/` and the repository root, shown as `frontend` and `e2e`).
Docker base images and GitHub Actions versions are not covered.

The `scan` job does the following:

| Runs on | What it does |
|---|---|
| Every pull request | Reports findings only. The check stays green, so it never blocks merging; keep it out of the required checks |
| Daily at 09:00 UTC, or started from the Actions tab | Reports findings and opens or updates GitHub issues. Green when it runs, whatever it finds; fails only if a scan cannot run |

| Severity | PR warning | Job summary | GitHub issue |
|---|---|---|---|
| High, critical | Yes | Yes | Yes |
| Low, moderate | No | Yes | No |
| Unknown (Python advisory with no severity on [OSV.dev](https://osv.dev)) | No | Yes | No |

**Issues.** Each vulnerable package gets one issue per scan, titled `[deps] <scope>: <package>` and labelled
`dependency-scan`. Later runs update the open issue instead of creating another, so keep its title and
label unchanged. Nothing is closed automatically and no pull requests are opened: put `Closes #<issue>` in
the pull request that fixes it. An issue closed while the package is still vulnerable is opened again on
the next run.

**Accepting a risk.** Add the Python advisory to `IGNORED_PIP_VULNS` in
[.github/scripts/report_vulnerabilities.py](../../.github/scripts/report_vulnerabilities.py). npm findings have no ignore list, so
they need a fix or an npm `overrides` entry.

**Changing the threshold.** Set `MIN_SEVERITY` in the same script.

To scan locally without creating issues, run this from the repository root (needs npm):

```
pip install pip-audit
python .github/scripts/report_vulnerabilities.py
```
