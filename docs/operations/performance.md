# Performance targets

These Release 2 success criteria are approved, but staging measurements have not been recorded;
the baseline is pending a staging run.

| Scenario | Approved success criterion | Baseline |
| --- | --- | --- |
| Import 30 days of Toast sales | p95 completion time of 120 seconds or less across 10 runs | Pending staging |
| Load the authenticated dashboard | p95 of 3 seconds or less across 10 warm runs, measured until dashboard data is visible | Pending staging |

For each import run, record the date range, Toast order and item counts, app version, and whether
the app or database was cold. Exclude platform wake-up time from the proposed import target, but
measure it separately. For dashboard runs, use the same staging restaurant and browser, wait for
the app and database to be warm, and record the time from navigation start until the dashboard's
primary data is visible once real dashboard data is available.

An opt-in Playwright benchmark is available through the
[`staging-performance` workflow](../../.github/workflows/performance.yml). It measures ten warm dashboard loads and ten imports of the same inclusive 30-day Toast window,
reports p95, the staging health-check warm-up time, imported order/item counts, and uploads a JSON
Lines artifact with one result per scenario and the deployed commit. The tests fail if either
approved p95 threshold is exceeded.

The dashboard benchmark currently waits for the static "How POWR is doing" heading, so it measures
the app shell and session check rather than real dashboard data. Its results cannot yet establish
the dashboard data-load baseline. The heading has a 30-second visibility timeout; slower loads
may fail before a result is recorded.

To run it, configure the staging environment variables `STAGING_API_URL` and `STAGING_APP_URL`,
and the environment secrets `STAGING_PERF_EMAIL` and `STAGING_PERF_PASSWORD`. The account must
belong to a dedicated staging restaurant with synthetic data and a connected Toast location.
Choose a completed 30-day business-date range and confirm the test restaurant in the workflow
input. The import is repeated ten times over the same dates, so do not run it against a real
restaurant or production data. The workflow first checks that the staging API and database are
healthy, excluding service wake-up time from the import measurements.
Direct Playwright runs also require `PERF_IMPORT_ENABLED=yes` to confirm the dedicated test
restaurant before running imports.

After a run, review the artifact and update the Baseline column with the measured values, date
range, deployed commit, and order/item counts.
