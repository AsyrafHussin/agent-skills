# Laravel for Go Testing

Testing apps built with [Laravel for Go](https://laravel.com/go) (`go.laravel.com` 0.7.x) with `go test` and `laraveltest`: tests that pass while the app is broken, fail for the wrong reason or are flaky, and the test to write. 28 rules across 6 categories.

**Version:** 1.5.0 (January 2027)

**Targets:** `go.laravel.com` 0.7.x on Go 1.27+; every example compiles against v0.7.0, and the examples were run against a working and a deliberately broken test app (two rules are proved by repeated runs instead)

## Overview

Each of these tests passes against a broken app; the rules show the test that fails:

- A request test without a queue fake: the `sync` queue runs a job with a missing delay at once
- A fake installed after the request: it recorded nothing, so "nothing was pushed" passes
- `eventtest` with `queuetest`: the faked events' queued listeners never reach the queue fake
- `AssertSentTimes[M](0)`: queued mail does not count
- `httpclienttest` without `PreventStrayRequests`: a wrong URL gets an empty `200`
- `ActingAs` with `AssertGuest`: a logout that logs nobody out passes; on API routes, a missing token guard or scope check passes too
- `AssertValid()`: passes on a `500`
- `AssertRedirect` alone: the page it lands on can be a `500`
- `AssertJSONMissing(map{"password": "password"})` and `AssertProp`: a leaked hash or email passes
- `/posts/1` on SQLite: in a fresh test database with no rows from migrations or seeders, the first auto-increment ID is 1
- `client.Attempt(job).AssertSucceeded()`: the job may have done nothing, and the last attempt and `Failed` never ran

A new app also ships `testing-laravel-go-apps` in `.agents/skills/` (one of nine skills there, with `upgrading-laravel-go` for moving to a new version); this skill complements it and corrects two points in it. For app code use `laravel-go-best-practices`.

## Categories

### 1. Fakes (Critical)
The sync queue and the queue fake, install order, stacked fakes, sent versus queued mail, stray requests and processes, queued notifications, faked disks.

### 2. HTTP (Critical)
Real logins and API tokens versus `ActingAs`, authorization for every actor, CSRF, `AssertValid`, followed redirects, exhaustive JSON and Inertia assertions, the error behind a status.

### 3. Setup (High)
IDs, one client per test, state per application for parallel tests.

### 4. Database (High)
Asserting the right row, factories with the acting owner, savepoint errors.

### 5. Background Work (High)
Job attempts, retries, `Failed` and `Retryable`, background errors, the schedule and ticks.

### 6. Time (Medium)
The application clock and exact comparisons.

## Rules

| Rule | Category | Impact |
|------|----------|--------|
| `fake-queue-vs-sync` | Fakes | CRITICAL |
| `fake-install-before-the-request` | Fakes | CRITICAL |
| `fake-stacked-fakes` | Fakes | CRITICAL |
| `fake-mail-sent-vs-queued` | Fakes | HIGH |
| `fake-http-and-processes-strict` | Fakes | HIGH |
| `fake-notification-queued` | Fakes | HIGH |
| `fake-disk` | Fakes | HIGH |
| `http-real-login-vs-acting-as` | HTTP | CRITICAL |
| `http-api-tokens` | HTTP | CRITICAL |
| `http-authorization-matrix` | HTTP | CRITICAL |
| `http-csrf-cross-site` | HTTP | HIGH |
| `http-assert-valid-is-not-success` | HTTP | HIGH |
| `http-redirects-are-followed` | HTTP | HIGH |
| `http-json-exhaustive` | HTTP | HIGH |
| `http-inertia-scope` | HTTP | HIGH |
| `http-check-the-error` | HTTP | HIGH |
| `setup-no-hard-coded-ids` | Setup | HIGH |
| `setup-one-client-per-test` | Setup | HIGH |
| `setup-parallel-tests` | Setup | MEDIUM |
| `db-assert-the-row-you-changed` | Database | HIGH |
| `db-factory-for-the-acting-user` | Database | HIGH |
| `db-savepoint-open-is-an-app-bug` | Database | HIGH |
| `bg-attempt-assert-the-effect` | Background Work | HIGH |
| `bg-attempt-retries-and-failed` | Background Work | HIGH |
| `bg-attempt-retryable` | Background Work | HIGH |
| `bg-background-errors` | Background Work | HIGH |
| `bg-schedule-and-ticks` | Background Work | MEDIUM |
| `time-read-the-app-clock` | Time | MEDIUM |

## Usage

```
Review these Laravel for Go tests for ones that pass while the app is broken
Write tests for the posts endpoints of my Laravel for Go app
Why does my Laravel for Go test pass when the feature is broken?
```

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-go-testing
```

## License

MIT
