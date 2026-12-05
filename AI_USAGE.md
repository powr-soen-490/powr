# AI usage in POWR

The course encourages AI use as long as it is acknowledged. This file records which AI tools we used, what they helped build, how we checked their output, and what went wrong. Sections 1 to 6 cover Release 1 (Sep 9 – Nov 17, 2026). Section 7 adds Release 2 so far (Iterations 5 and 6, from Nov 18, 2026). The file is updated at the end of each iteration.

**In short:** most of POWR's code was written with AI assistance and reviewed, tested and corrected by the team. 176 of the 181 source files that carry a declaration say "50% or more AI-generated". Every feature was checked by automated tests, CI, a human code review and a stakeholder demo. Reviews caught real bugs in AI-generated code, listed in sections 5 and 7.4. On Dec 3, 2026, 328 of the 331 declared source files say "50% or more AI-generated".

## 1. AI tools we used

| Tool | How we used it | Evidence |
|---|---|---|
| **Claude** (Anthropic), mostly through Claude Code | Main coding assistant: backend (FastAPI, SQL, Toast integration), frontend pages, tests, CI workflows, scripts. Also used to draft documentation (release notes, wiki pages, READMEs). | [`AGENTS.md`](AGENTS.md) (which `CLAUDE.md` imports) gives Claude the project's architecture rules. PRs [#16](https://github.com/powr-soen-490/powr/pull/16), [#147](https://github.com/powr-soen-490/powr/pull/147), [#179](https://github.com/powr-soen-490/powr/pull/179) name it. The Release 1 notes end with an AI acknowledgement. |
| **GitHub Copilot** | Code suggestions accepted during the staging deployment and feature-flag work | 6 commits carry `Co-authored-by: Copilot`, in the work for [PR #141](https://github.com/powr-soen-490/powr/pull/141) (staging deployment) and [PR #145](https://github.com/powr-soen-490/powr/pull/145) (Flagsmith feature toggles) |
| **AI writing assistant** | Repolishing the text of the brand identity proposal | [`docs/design/brand/`](docs/design/brand/) |

Any AI agent working in the repository must follow [`AGENTS.md`](AGENTS.md): the architecture and coding rules and the declaration policy. `CLAUDE.md` only imports it.

## 2. How we declare AI use

We declare AI use at three levels, so a reader can always tell what was AI-assisted:

1. **Every source file** starts with a declaration header, using one of three levels defined in [`AGENTS.md`](AGENTS.md): `No substantial AI-generated code`, `Below 50% AI-generated`, or `50% or more AI-generated`. A human-authored baseline line can be added for files a person mostly wrote.
2. **Every feature or fix pull request** has an "AI declaration" section with the level and the list of AI-assisted files.
3. **Commits** acknowledge AI use in the message.

[`.github/scripts/check_headers.py`](.github/scripts/check_headers.py) runs in CI and fails the build when a source file has no header or an invalid level, so a missing declaration can't be merged.

**Declared levels at the end of Release 1** (files on `master` with a header):

| Level | Files |
|---|---|
| 50% or more AI-generated | 176 |
| Below 50% AI-generated | 3 (`playwright.config.ts`, `frontend/vite.config.ts`, `.github/workflows/playwright.yml`) |
| No substantial AI-generated code | 2 (`frontend/eslint.config.js`, `frontend/tests/example.test.js`) |

Since then, the repository layout cleanup ([#198](https://github.com/powr-soen-490/powr/pull/198)) moved some of these files and deleted the placeholder test `example.test.js`. Today: 177 files at "50% or more", 3 at "Below 50%" (`e2e/playwright.config.ts`, `frontend/vite.config.ts`, `.github/workflows/playwright.yml`) and 1 at "No substantial" (`frontend/eslint.config.js`). After the second clean-up step of [#194](https://github.com/powr-soen-490/powr/issues/194), `playwright.yml` became a job of `ci.yml` (declared "50% or more"), so there are 200 files at "50% or more", 2 at "Below 50%" and 1 at "No substantial".

**Gaps we know about:** PRs [#11](https://github.com/powr-soen-490/powr/pull/11), [#13](https://github.com/powr-soen-490/powr/pull/13) and [#159](https://github.com/powr-soen-490/powr/pull/159) still have no AI declaration section ([#14](https://github.com/powr-soen-490/powr/pull/14) has one now). Their authors are adding one. Every Release 2 pull request so far has a declaration (section 7.1).

## 3. AI-assisted features

All three features delivered in Release 1 were built with substantial AI assistance (each PR below declares "50% or more AI-generated" unless noted).

### U-S #1: Sign up and log in ([#38](https://github.com/powr-soen-490/powr/issues/38))
**What AI helped with:** the auth tables and migration, the sign-up/login/logout service with Argon2id hashing and login rate limiting, the restaurant-scoping dependency and owner guard, the login and sign-up pages, and the unit, integration and end-to-end tests.
**Pull requests:** [#129](https://github.com/powr-soen-490/powr/pull/129) auth tables, [#130](https://github.com/powr-soen-490/powr/pull/130) auth service, [#131](https://github.com/powr-soen-490/powr/pull/131) authorization, [#132](https://github.com/powr-soen-490/powr/pull/132) pages, [#134](https://github.com/powr-soen-490/powr/pull/134) tests, [#150](https://github.com/powr-soen-490/powr/pull/150) session-restore fix.
**Written mainly by the team:** the design foundations and the rough sketches behind the pages ([#126](https://github.com/powr-soen-490/powr/pull/126), [#128](https://github.com/powr-soen-490/powr/pull/128): "No AI-generated code").

### U-S #3: Connect the restaurant's Toast POS ([#10](https://github.com/powr-soen-490/powr/issues/10))
**What AI helped with:** the provider-independent `PosAdapter` interface and internal models, the AES-256-GCM credential vault, the `ToastAdapter` (orders, menus, stock), retries and rate-limit backoff, the fake Toast server and recorded-response tests, automatic restaurant GUID lookup, and saving and reusing the Toast token with a "Needs reconnect" state.
**Pull requests:** [#139](https://github.com/powr-soen-490/powr/pull/139), [#144](https://github.com/powr-soen-490/powr/pull/144), [#147](https://github.com/powr-soen-490/powr/pull/147), [#153](https://github.com/powr-soen-490/powr/pull/153), [#159](https://github.com/powr-soen-490/powr/pull/159) (declaration missing), [#167](https://github.com/powr-soen-490/powr/pull/167), [#179](https://github.com/powr-soen-490/powr/pull/179).
**Decided by the team:** using an adapter so Square can be added later, testing without ever calling Toast from CI, and reusing tokens because Toast recommends at most 2 logins per hour.

### U-S #4: Import Toast menu and sales history ([#52](https://github.com/powr-soen-490/powr/issues/52))
**What AI helped with:** the import schema, the background import job with a bookmark so it can resume, fetching one business day at a time, the allow-list mapper that keeps customer data out, the import page, the mock Toast data script, and the PII and duplicate tests.
**Pull requests:** [#171](https://github.com/powr-soen-490/powr/pull/171) import pipeline, [#156](https://github.com/powr-soen-490/powr/pull/156) import page, [#168](https://github.com/powr-soen-490/powr/pull/168) mock data, [#176](https://github.com/powr-soen-490/powr/pull/176) navigation link, [#177](https://github.com/powr-soen-490/powr/pull/177) PII and duplicate tests.
**Decided by the team:** the void and refund rule, business days instead of calendar days, and never storing customer data.

### Infrastructure and tooling
**What AI helped with:** project structure ([#16](https://github.com/powr-soen-490/powr/pull/16)), Codecov in CI ([#138](https://github.com/powr-soen-490/powr/pull/138)), staging deployment and continuous delivery ([#141](https://github.com/powr-soen-490/powr/pull/141), with Copilot), Flagsmith feature toggles ([#145](https://github.com/powr-soen-490/powr/pull/145), with Copilot), the dependency scanner ([#146](https://github.com/powr-soen-490/powr/pull/146)), Release Please and commitlint ([#151](https://github.com/powr-soen-490/powr/pull/151)), and pgAdmin in Docker ([#170](https://github.com/powr-soen-490/powr/pull/170)).

### Documentation
Claude helped draft the Release 1 notes, several wiki pages and the READMEs in `docs/design/`. The team reviewed and edited them. The hi-fi mockups were designed by the team in Canva.

## 4. How we checked AI-generated code

AI output was never merged on trust. Every AI-assisted change went through the same checks:

1. **Automated tests that check behaviour, not just status codes.**
   - Backend integration tests run against a real PostgreSQL database and check what was actually stored (for example the Argon2id hash prefix and the timezone-aware EULA acceptance).
   - Tenant isolation tests check that one restaurant can never read another's data.
   - Toast is tested with a fake Toast server and a recorded, scrubbed week of data. A test fails the run if a real Toast request is made.
   - The import tests check that a failed import resumes from its bookmark without fetching day 1 again, and that a re-run creates no duplicate orders.
   - A PII test checks that no customer data reaches the database.
   - Playwright drives the real frontend and backend through sign-up, logout (checking the session is gone on the server) and login.
2. **CI on every pull request:** Ruff lint and format, strict mypy, ESLint, the TypeScript compiler, Vitest, pytest with Codecov (80% target), Playwright, commitlint, the declaration check, and dependency scanning. AI code that doesn't type-check or breaks a test can't be merged.
3. **Human code review:** every feature PR needs an approval. 21 of the 23 Release 1 feature and fix PRs had a substantive review. Reviewers often ran the tests locally or attached screenshots ([#129](https://github.com/powr-soen-490/powr/pull/129), [#131](https://github.com/powr-soen-490/powr/pull/131), [#144](https://github.com/powr-soen-490/powr/pull/144), [#146](https://github.com/powr-soen-490/powr/pull/146), [#153](https://github.com/powr-soen-490/powr/pull/153), [#168](https://github.com/powr-soen-490/powr/pull/168)), and checked the work against the story's acceptance criteria ([#133](https://github.com/powr-soen-490/powr/pull/133), [#167](https://github.com/powr-soen-490/powr/pull/167)).
4. **Project rules given to the AI:** [`AGENTS.md`](AGENTS.md), imported by `CLAUDE.md`, tells the assistant the architecture rules (layering, restaurant scoping, token reuse, no raw POS payloads outside the adapter, `Decimal` for money, UTC timestamps), so its output starts closer to our standards.
5. **Stakeholder demo:** each story was demoed on staging to the stakeholder, who signed off on Nov 17, 2026.

## 5. Problems found in AI-generated code and how we fixed them

| PR (declared level) | Problem | How it was caught | Fix |
|---|---|---|---|
| [#147](https://github.com/powr-soen-490/powr/pull/147) ToastAdapter (50% or more) | Voided orders were dropped entirely, and the Toast HTTP client was never closed | Code review | Voided lines are now stored with `is_voided` and left out of totals and forecasts; the client is closed after each run ([a8de4e8](https://github.com/powr-soen-490/powr/commit/a8de4e8)) |
| [#177](https://github.com/powr-soen-490/powr/pull/177) PII tests (50% or more) | The test meant to prove no customer data is stored skipped the mapper it was supposed to test, so it would pass even if the mapper leaked PII | Code review | The test now goes through the real allow-list mapper |
| [#159](https://github.com/powr-soen-490/powr/pull/159) Toast endpoints (declaration missing) | Voided orders were counted as revenue, and some tests never reached the validation they claimed to test | Code review | Both fixed before merge |
| [#129](https://github.com/powr-soen-490/powr/pull/129)–[#131](https://github.com/powr-soen-490/powr/pull/131) auth (50% or more) | No database check that emails are stored lower-case, no logging on login, session IDs sent to the database without validation | Code review | Email `CHECK` constraint, login logging, session IDs parsed as UUIDs ([8aed59a](https://github.com/powr-soen-490/powr/commit/8aed59a)) |
| [#16](https://github.com/powr-soen-490/powr/pull/16) project structure (Claude) | Moving pytest to `requirements-dev.txt` would have broken CI | Code review | CI updated before merge |
| [#144](https://github.com/powr-soen-490/powr/pull/144) credential vault (50% or more) | The reviewer asked for `pos_credentials` to be scoped by `restaurant_id`, a `TIMESTAMPTZ` expiry, and clearing the old token when credentials change. **The PR was merged without these changes.** | Code review, then the Release 1 grading | The expiry was later changed to `TIMESTAMPTZ`. **Restaurant scoping is still open** and is the first security fix of Release 2 |
| Several routers (Release 1 grading) | AI-generated route handlers ran SQL directly and some functions grew past 100 lines, breaking the layering rule in `AGENTS.md` | Release 1 code-quality grading | Auth SQL moved into `modules/auth` in #194; splitting long functions is still planned |

**What we learned:**
- AI-generated code passes its own tests easily. The bugs above were found by **people reading the code**, so review stays mandatory.
- AI-written tests need extra care: a test can look complete and still not test anything (#159, #177). Reviewers must check that each test actually reaches the code it names.
- A requested change must be made or answered before approval (#144). The AI won't flag a security gap that a reviewer already pointed out.
- Business rules (voids, business days, Toast login limits) came from the team, the stakeholder and Toast's documentation, not from the AI. The void rule was wrong twice (#147, #159) until reviewers caught it; it is now written down as one rule in [`docs/integrations/toast.md`](docs/integrations/toast.md#voids-and-refunds) (voided: stored but not counted; refunded: counted, because the food was made).

## 6. Rules for Release 2
- Every PR has an AI declaration listing the AI-assisted files; no approval without one.
- Reviewers check AI-written tests reach the code they claim to test.
- New business rules go into `AGENTS.md` so every assistant follows them.
- This file is updated at the end of each release with the new features, checks and problems.

## 7. Release 2 so far (Iterations 5 and 6, from Nov 18, 2026)

### 7.1 Pull requests and their declarations
Every Release 2 pull request has an AI declaration and at least one approving review.

| Pull request | Story | Declared | Reviews |
|---|---|---|---|
| [#166](https://github.com/powr-soen-490/powr/pull/166) Invite a kitchen manager (backend) | U-S #2 ([#114](https://github.com/powr-soen-490/powr/issues/114)) | 50% or more | 1 approval |
| [#181](https://github.com/powr-soen-490/powr/pull/181) Recipe builder (backend and Menu Mapping) | U-S #5 ([#60](https://github.com/powr-soen-490/powr/issues/60)) | 50% or more | 2 approvals, 1 comment |
| [#203](https://github.com/powr-soen-490/powr/pull/203) Vendors, pack sizes and order rules | U-S #8 ([#67](https://github.com/powr-soen-490/powr/issues/67)) | 50% or more | detailed review, then 2 approvals |
| [#207](https://github.com/powr-soen-490/powr/pull/207) Vendor marketplace | U-S #9 ([#186](https://github.com/powr-soen-490/powr/issues/186)) | 50% or more | 2 change requests, then 2 approvals |
| [#206](https://github.com/powr-soen-490/powr/pull/206) Dashboard v2 | U-S #16 ([#191](https://github.com/powr-soen-490/powr/issues/191)) | 50% or more | 1 approval, 4 inline comments |
| [#200](https://github.com/powr-soen-490/powr/pull/200) Forecasting baselines | Spike [#51](https://github.com/powr-soen-490/powr/issues/51) | 50% or more | 1 change request, then 2 approvals |
| [#197](https://github.com/powr-soen-490/powr/pull/197), [#198](https://github.com/powr-soen-490/powr/pull/198), [#201](https://github.com/powr-soen-490/powr/pull/201) Code-quality refactor and repository clean-up | Release 1 feedback, [#194](https://github.com/powr-soen-490/powr/issues/194) | 50% or more | #197 and #198: 2 approvals each (1 change request on #198); #201: 1 approval and 2 reviews asking for changes |
| [#195](https://github.com/powr-soen-490/powr/pull/195), [#196](https://github.com/powr-soen-490/powr/pull/196), [#199](https://github.com/powr-soen-490/powr/pull/199) Mockups and this file | Spike [#190](https://github.com/powr-soen-490/powr/issues/190), Release 1 feedback | 50% or more (documentation) | 1–2 approvals each |

### 7.2 What AI helped with, and what the team decided
- **Invites (U-S #2):** AI wrote the hashed one-time invite links, the accept endpoint and its tests. The team decided that only owners invite, that a link works once and expires, and asked for rate limiting and a EULA version check on the public accept endpoint.
- **Recipe builder (U-S #5):** AI wrote the dated recipe versions, unit conversion to one base unit and the modifier lines. The team chose versioned recipes so past forecasts keep the recipe that was valid on each day.
- **Vendors and marketplace (U-S #8, #9):** AI wrote the vendor and pack tables, the CSV import, the marketplace catalogue and its seed. The team ran the data-source spike ([#185](https://github.com/powr-soen-490/powr/issues/185)) and decided to seed a South Florida catalogue from real USDA Miami prices, because no distributor shares live data.
- **Dashboard v2 (U-S #16):** AI wrote most page code and the WCAG contrast test on the colour tokens. The layout, brand and every screen come from the team's mockups, approved at the design meeting.
- **Forecasting baselines:** AI wrote the seasonal-naive and moving-average backtest. The team chose the metrics (WAPE, bias, MASE) and the 14-day horizon.

### 7.3 New checks in Release 2
- **Contrast test:** `frontend/src/styles/tokens.test.ts` fails the build if any text or control colour drops below WCAG AA, in light and dark themes. It was added with Dashboard v2, so an AI restyle can't quietly make text unreadable.
- **Declaration check covers more files:** after the review of [#198](https://github.com/powr-soen-490/powr/pull/198), `check_headers.py` also checks `Dockerfile.dev`.
- **Reviewers run the branch:** on [#203](https://github.com/powr-soen-490/powr/pull/203), the reviewer ran the feature locally and tried bad input on purpose, which found the problems in 7.4.

### 7.4 Problems found in AI-generated code and how we fixed them

| PR (declared level) | Problem | How it was caught | Fix |
|---|---|---|---|
| [#203](https://github.com/powr-soen-490/powr/pull/203) vendors (50% or more) | Restaurant A could add items to restaurant B's vendor or ingredient: the write path never checked that both belonged to the caller | Code review, by trying it with two restaurants | Vendor and ingredient are loaded by `restaurant_id` before any insert, with a tenant-isolation test |
| [#203](https://github.com/powr-soen-490/powr/pull/203) vendors (50% or more) | The CSV import promised row-by-row errors, but an extra column, `NaN`, `Infinity` or a missing ingredient failed the whole upload (500 or a wrong 409), and the Import CSV button sent a mock vendor ID | Code review, by uploading bad files on purpose | Each bad row is now rejected with a reason and the valid rows are kept; the button uses the real vendor |
| [#207](https://github.com/powr-soen-490/powr/pull/207) marketplace (50% or more) | Any user could change the restaurant's address; search limited results before sorting by price; new ingredients and the copied vendor were saved in separate transactions | Code review (2 change requests, 14 comments) | Owner-only address, cheapest-first search, one transaction, and a seed that keeps real price dates |
| [#200](https://github.com/powr-soen-490/powr/pull/200) forecasting baselines (50% or more) | One dish with flat sales made MASE disappear for every dish, and the tests only used one dish | Code review, by running it with a constant dish | MASE skips that dish only; tests with several dishes |
| [#201](https://github.com/powr-soen-490/powr/pull/201) clean-up (50% or more) | Sign-up reported any database error as "account already exists" | Code review | Only a taken email gives the 409 |
| [#181](https://github.com/powr-soen-490/powr/pull/181) recipe builder (50% or more) | Saving cleared the draft even if the user kept editing or switched dishes | Code review | **Not fixed yet:** the PR was approved with it open |
| [#206](https://github.com/powr-soen-490/powr/pull/206) Dashboard v2 (50% or more) | A kitchen manager's page asked for the owner-only Toast status every minute and got a 403 each time; a CSS file grew past the 500-line limit | Code review | **Not fixed yet** |
| [#166](https://github.com/powr-soen-490/powr/pull/166) invites (50% or more) | The public accept endpoint had no rate limit and did not check the EULA version | Code review | Both added before Release 2 |

**What we learned in Release 2:**
- Two reviewed problems (#181, #206) were approved as "non-blocking" and are still open. From now on, a non-blocking comment gets its own issue before the PR is merged, so it isn't forgotten.
- The most serious bug (#203, one restaurant writing into another's data) passed every test the AI wrote, because those tests only used one restaurant. Reviewers now try each feature with two restaurants and with bad input, not only by reading the code.

