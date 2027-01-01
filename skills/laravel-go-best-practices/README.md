# Laravel for Go Best Practices

Best practices for apps built with [Laravel for Go](https://laravel.com/go) (`go.laravel.com` 0.7.x): the mistakes that compile and still behave wrongly (plus a few configuration and deploy mistakes), and the version to write. 44 rules across 7 categories.

**Version:** 1.5.0 (January 2027)

**Targets:** `go.laravel.com` 0.7.x on Go 1.27+; every Go example compiles against v0.7.0, and rules say which claims were tested

## Overview

Go's compiler catches type mistakes; Laravel for Go adds checks such as form fields that must exist. This skill covers what neither catches. Each of these compiles; the rules say which were tested on v0.7.0:

- `model.Save` on a struct built from a form sets every column it does not hold to NULL, 0 or false
- A query in `db.Transaction` that uses `r` instead of the callback's `ctx` runs outside the transaction, and a job dispatched with `r` runs even when the transaction rolls back
- `mail.Send` inside a transaction delivers the receipt for an order that is then rolled back
- `OrWhere` on a user's related query returns other users' rows
- `/users/{user}/posts/{post}` with `model.FromRoute` serves another user's post with `200`
- `r.Bind` skips the form's `Authorize` method, so any logged-in user can change any record
- Pointer fields in a PATCH form clear the columns the client left out
- A middleware that reads the user, added before `auth.Session`, makes every page return `500`, and `ActingAs` tests still pass
- A bare `go func` that uses `r` fails once the response is sent, and a panic in it ends the whole server
- An HTTP `500` from another service comes back with `err == nil`
- Jobs run once by default, a job whose model row is gone is deleted silently, and a renamed job type fails for good
- Workflow code outside a step, including `defer`, runs again on every advance
- The scheduler reads `DailyAt` in UTC, and one job type scheduled twice under the same lock without `Name` runs once
- `web.Abortf(500, ..)` sends its message to users even with debug mode off
- `/up` answers `200` while the database is unreachable
- A password reset that calls `auth.Login` signs in a user who turned on two-factor authentication without the code
- A personal access token created without scopes can delete data, and survives a password change

A new app also ships nine skills in `.agents/skills/` that describe how the framework works (including `upgrading-laravel-go` for moving to a new release); this skill complements them. For the React side of an Inertia app use `laravel-inertia-react`.

## Categories

### 1. Data (Critical)
Updates that write only what changed, defaulted columns, writes that skip hooks, transactions and what waits for the commit, eager loading, grouped OrWhere conditions, sort allow-lists, nullable columns and aggregates, chunking while writing, pagination links.

### 2. Authorization (Critical)
Nested routes scoped through the parent, form authorization through `r.Validate`, `Exists` rules that are not ownership, guest abilities, two-factor on every sign-in path, the login email and throttle, personal access token scopes.

### 3. Architecture (High)
Settings read once in `services.New`, services that hold no per-request values.

### 4. HTTP (High)
Partial updates, errors with a status, response structs, shared Inertia props, middleware order, signed URLs, no writes on GET.

### 5. Runtime (High)
Work that should not hold up the response, the HTTP client, the application clock.

### 6. Background Work (High)
Job retries, missing models, stable job names, listener errors, workflow replay, the scheduler.

### 7. Operations (Medium)
Debug mode and error messages, private files, the shared cache store, deployment, key rotation, file paths, frontend assets, logging.

## Rules

| Rule | Category | Impact |
|------|----------|--------|
| `data-update-not-save` | Data | CRITICAL |
| `data-transactions-use-the-callback-ctx` | Data | CRITICAL |
| `data-side-effects-after-commit` | Data | CRITICAL |
| `data-group-or-conditions` | Data | CRITICAL |
| `data-default-columns-need-pointers` | Data | HIGH |
| `data-bulk-writes-skip-hooks` | Data | HIGH |
| `data-eager-load` | Data | HIGH |
| `data-sort-allowlist` | Data | HIGH |
| `data-nullable-columns-and-aggregates` | Data | HIGH |
| `data-chunk-by-id-when-writing` | Data | HIGH |
| `data-pagination-keep-filters` | Data | MEDIUM |
| `auth-scope-nested-routes` | Authorization | CRITICAL |
| `auth-validate-runs-authorize` | Authorization | CRITICAL |
| `auth-exists-is-not-ownership` | Authorization | CRITICAL |
| `auth-two-factor-on-every-login` | Authorization | CRITICAL |
| `auth-guest-abilities` | Authorization | HIGH |
| `auth-login-email-and-throttle` | Authorization | HIGH |
| `auth-personal-access-token-scopes` | Authorization | HIGH |
| `arch-env-through-services` | Architecture | HIGH |
| `arch-services-hold-no-request-state` | Architecture | HIGH |
| `http-partial-updates` | HTTP | HIGH |
| `http-errors-with-status` | HTTP | HIGH |
| `http-responses-send-only-needed` | HTTP | HIGH |
| `http-inertia-shared-props` | HTTP | HIGH |
| `http-middleware-after-auth-session` | HTTP | HIGH |
| `http-signed-urls-read-the-url` | HTTP | HIGH |
| `http-no-writes-on-get` | HTTP | HIGH |
| `run-background-not-go-func` | Runtime | HIGH |
| `run-http-client` | Runtime | HIGH |
| `run-time-and-clock` | Runtime | MEDIUM |
| `jobs-retries-are-opt-in` | Background Work | HIGH |
| `jobs-missing-models` | Background Work | HIGH |
| `jobs-workflow-replay` | Background Work | HIGH |
| `jobs-listener-errors` | Background Work | MEDIUM |
| `jobs-stable-names` | Background Work | MEDIUM |
| `jobs-schedule-utc-names-and-locks` | Background Work | MEDIUM |
| `ops-debug-and-error-messages` | Operations | HIGH |
| `ops-private-files` | Operations | HIGH |
| `ops-shared-cache-store` | Operations | MEDIUM |
| `ops-deploy-checklist` | Operations | MEDIUM |
| `ops-app-key-rotation` | Operations | MEDIUM |
| `ops-paths-from-base-path` | Operations | MEDIUM |
| `ops-frontend-assets` | Operations | MEDIUM |
| `ops-logging-with-context` | Operations | MEDIUM |

## Usage

```
Review this Laravel for Go handler package for bugs that compile
Write a PATCH endpoint for posts in Laravel for Go
Why does my Laravel for Go job never retry?
```

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-go-best-practices
```

## License

MIT
