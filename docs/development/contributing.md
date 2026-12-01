# Contributing

Branches, commits and pull requests. Back to the [README](../../README.md).

## Branch naming
Name every branch `<type>/<issue-number>-<short-description>`, with a Conventional Commit type,
for example `feat/42-invite-flow` or `chore/194-repo-cleanup`.

The easiest way is to create it from the issue on GitHub: click "Create a branch" in the
Development section on the right, and change the suggested name (like
`8-set-up-basic-project-structure`) to add the type in front (`feat/8-set-up-basic-project-structure`).
The branch is then linked to the issue.

<img width=400 src=https://docs.github.com/assets/cb-28712/mw-1440/images/help/issues/create-a-branch.webp />

## Commit messages
Every commit pushed to a branch must follow the [Conventional Commits](https://www.conventionalcommits.org/) specification. Because we merge with standard merge commits rather than squashing, CI checks every commit on your branch and blocks the pull request if any commit violates the syntax.

Format: `<type>(<optional-scope>): <description>`

- **Types**:
  - `feat`: A new feature (bumps minor version, e.g., `0.1.0` -> `0.2.0`)
  - `fix`: A bug fix (bumps patch version, e.g., `0.1.0` -> `0.1.1`)
  - `chore`: Maintenance, config, dependencies (no version bump)
  - `docs`: Documentation changes only (no version bump)
  - `refactor`: Code changes that neither fix a bug nor add a feature
  - `test`: Adding or updating tests
  - `ci`: CI/CD workflow updates

- **Issue References & Scopes**:
  Place the issue number or component in the scope:
  - `feat(#8): add basic restaurant layout table`
  - `fix(backend): [#12] resolve order creation timeout`
  - `chore: update dependencies`

- **Breaking Changes**:
  Add `!` after the type/scope or add a `BREAKING CHANGE:` footer to trigger a major bump:
  - `feat!: switch auth scheme to oauth2`

## Pull request process
1. **Title**: Include the issue reference in brackets (e.g., `[#8] Set up basic project structure`).
2. **Reviewers**: Assign at least 2 reviewers (at least 1 approval required before merge).
3. **Checks**: Ensure all CI checks pass (lint, unit and integration tests, e2e tests and `commitlint`; see [ci.md](ci.md)).
4. **Branch state**: Ensure your branch is up to date with `master` (merge `master` into it).
5. **Merge Method**: Always select **"Merge pull request"** (create a merge commit). **Never** select "Squash and merge".
