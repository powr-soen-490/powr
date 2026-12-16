# Secure One-Time Links Spike (#162)

What I learned about one-time links (invites and password resets) and how powr uses it. Read this
before adding another link that gives someone access, for example an email-verification link.
Back to the [README](../../README.md).

- **Code:** `backend/app/modules/invites/` (invite links), `backend/app/modules/access_requests/`
  (owner invites sent by the powr team), `backend/app/modules/auth/reset_service.py` (password reset)
- **Tests:** `backend/tests/integration/test_invites.py`, `test_invite_join.py`,
  `test_access_requests.py`, `backend/tests/unit/test_invite_tokens.py`
- **Related:** U-S #17 [#217](https://github.com/powr-soen-490/powr/issues/217), task
  [#220](https://github.com/powr-soen-490/powr/issues/220) (PR #257), the invite backend (PR #166),
  password reset (PR #252)

## 1. Why this changed since the spike was opened

When I opened #162, the links were for U-S #2: an owner inviting a kitchen manager. On Nov 30 the
stakeholder told us he is the only user, and U-S #2 was closed as not planned. The links did not go
away. Since Iteration 6 the powr team approves everyone who joins (#220), so **every new owner gets
in through a one-time link**, and password reset (#216) uses the same idea. That makes the link
the front door of the app, so getting it right matters more than before.

## 2. The rules, and where powr follows them

| Rule | Source | In powr |
|---|---|---|
| The token comes from a cryptographically secure generator and is long enough not to be guessed | OWASP Forgot Password Cheat Sheet; Python `secrets` docs (32 bytes, 256 bits, is enough for typical use) | `secrets.token_urlsafe(32)`: 256 random bits (`invites/service.py`) |
| Store only a hash of the token | OWASP Forgot Password Cheat Sheet | Only the SHA-256 hex digest is saved (`token_hash`). A database leak gives no usable links. Test: `test_hash_is_sha256_hex_and_never_the_token_itself` |
| A link works once | OWASP Forgot Password Cheat Sheet | One `UPDATE … WHERE accepted_at IS NULL AND revoked_at IS NULL AND expires_at > NOW() RETURNING …` (`claim_invite`). Test: `test_a_link_works_only_once`, `test_two_simultaneous_accepts_create_only_one_account` |
| A link expires | OWASP Forgot Password Cheat Sheet | Kitchen manager: 72 hours. Owner invited by the powr team: 7 days. Password reset: 1 hour |
| A link can be cancelled, and a new link replaces the old one | #42 acceptance criteria | `revoked_at`; inviting the same email again revokes the pending link. Test: `test_inviting_again_sends_a_new_link_and_the_old_one_stops_working` |
| Guessing is slowed down | OWASP Forgot Password Cheat Sheet | 10 failed accepts per IP per 15 minutes. Test: `test_accept_is_refused_after_too_many_invalid_links` |
| Bad input does not use up the link | — (found while building it) | The password and EULA version are checked before the `UPDATE`. Test: `test_weak_password_or_wrong_eula_does_not_use_up_the_link` |

### Why SHA-256 and not Argon2

Passwords are hashed with Argon2id because people choose short, guessable passwords, so the hash
has to be slow. A token is 256 random bits: nobody can try enough guesses for speed to matter. A
fast hash also lets the database find the invite by its hash with an index. Slow hashing would only
make every accept slower without making it safer.

### Why one `UPDATE`, not "check, then mark used"

If the code first reads the invite, checks it, and then marks it used, two clicks at the same time
can both pass the check and create two accounts. The PostgreSQL documentation on transaction
isolation (Read Committed, the default) explains what happens instead with one `UPDATE`: the second
transaction waits for the first, then checks its `WHERE` again on the updated row. By then
`accepted_at` is set, so it matches no row and gets nothing back. The check and the claim are one
step, and `test_two_simultaneous_accepts_create_only_one_account` runs two accepts at once to
prove it.

## 3. What I had to adapt to powr

- **Owner invites have no restaurant.** Since #205, an account can exist without a restaurant, so an
  owner invite has `restaurant_id` NULL. The same claim has to refuse using an owner link to join
  someone else's restaurant. Test: `test_an_owner_invite_cannot_be_used_to_join_a_restaurant`.
- **An archived restaurant's links stop working.** The claim only matches invites whose restaurant
  is not archived.
- **The rate limit needs the real client IP.** On Render, every request comes through a proxy. Until
  `FORWARDED_ALLOW_IPS` was set (review of PR #243), every user had the proxy's IP, so 10 wrong links
  from anyone would have locked out everyone. A limit per IP only works if the IP is the client's.
- **The link has to open a page that can use it.** When I tested the whole flow with real emails,
  the link opened the login page, because the page that accepts it, `/accept-invite`, doesn't exist
  yet (#226). The link is now built from `FRONTEND_BASE_URL`, the same setting the password reset
  uses (falling back to the first CORS origin), so both kinds of link point to the same app.
- **The powr team's pages answer 404, not 403.** A 403 tells an attacker the page exists. Only a
  script with database access can make someone a platform admin, and the flag is read from the
  database on every request. Test: `test_only_platform_admins_reach_the_endpoints`.

## 4. Still open (for #226)

- **Put the invite token in the URL fragment.** Password reset links use `/reset-password#token=…`:
  a browser never sends the fragment to a server, so the token can't end up in Vercel's or
  Render's request logs or in a `Referer` header. Invite links still use `/accept-invite?token=…`.
  When #226 builds the page, it should read the token from the fragment, and
  `access_requests/service.py` (`ACCEPT_PATH`) should change to match.
- Set `Referrer-Policy: no-referrer` on the accept and reset pages, as the OWASP cheat sheet
  recommends for pages that carry a token.

## 5. Checklist for the next one-time link

1. `secrets.token_urlsafe(32)`; save only `sha256(token)`.
2. Claim it with one `UPDATE … WHERE <unused, not revoked, not expired> RETURNING`.
3. Validate the rest of the request before the claim.
4. Short expiry, chosen for the use (1 hour for a reset, days for an invite).
5. Rate-limit failures per IP, and check the IP is the client's behind the proxy.
6. Build the link from `FRONTEND_BASE_URL`, with the token in the fragment.
7. Test: used twice, two at once, expired, revoked, unknown, bad input.

## Sources

- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- Python, [`secrets`](https://docs.python.org/3/library/secrets.html) and [`hashlib`](https://docs.python.org/3/library/hashlib.html)
- PostgreSQL 16, [Transaction Isolation](https://www.postgresql.org/docs/16/transaction-iso.html) (Read Committed) and [UPDATE](https://www.postgresql.org/docs/16/sql-update.html) (`RETURNING`)
- Uvicorn, [Settings: `--forwarded-allow-ips`](https://www.uvicorn.org/settings/)
- MDN, [`Referrer-Policy`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Referrer-Policy)
