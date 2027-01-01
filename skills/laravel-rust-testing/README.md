# Laravel for Rust Testing

Testing apps built with [Laravel for Rust](https://laravel.com/rust) (`laravel-rust` 0.7.x) with `#[laravel::test]`: the tests that pass while the app is broken (or fail for the wrong reason, or are flaky), and the test to write instead. 21 rules across 6 categories.

**Version:** 1.5.0 (January 2027)

**Targets:** `laravel-rust` 0.7.x; every example compiles against 0.7.0 (Rust 1.100), and rules say which claims were tested

## Overview

Laravel for Rust's testing tools are good, and each has a way to give false confidence. Each of these compiles; the rules say which were tested on 0.7.0:

- `let _ = queue::fake();` drops the fake at once, so the real job runs and nothing is recorded
- `acting_as` never puts the user in the session, so a logout that does nothing still passes `assert_guest()`, and it fires no login events
- `acting_as` grants every token scope, so a delete route without `RequireScopes` passes
- `assert_valid(..)` passes on a `500`, because a crash has no validation errors
- `.has("user").missing("user.password")` passes while the page sends the user's other columns
- `assert_inertia()` checks no status, so assertions written for success can pass on a `403` Inertia page
- A database assertion without `.await` never runs
- `app.job(job).await;` passes when the job errors or panics
- `event::fake()` with `queue::fake()` makes `assert_nothing_pushed()` pass although a listener queues a job
- `client::fake()` answers any URL with an empty `200`
- The `sync` test queue runs a delayed job at once, never retries, and runs a unique job again for each dispatch awaited after the last one finished
- A workflow stub with a misspelled step name runs the real step
- Tests run with `APP_DEBUG=true`, so assertions on a 5xx error's message pass that production replaces: the JSON error for a request that expects JSON carries "Server Error" (only `abort_with` messages are kept), and with debug off error pages, Inertia ones included, show the status's reason

A new app ships `testing-laravel-rust-apps` in `.agents/skills/`; this skill complements it. For app code use `laravel-rust-best-practices`.

## Categories

### 1. Fakes (Critical)
Binding fakes and installing them before use, the sync queue, stacked fakes, the HTTP client, mail, storage and feature flags.

### 2. HTTP (Critical)
Real logins versus `acting_as`, the authorization matrix, exhaustive response assertions, validation and error assertions.

### 3. Setup (High)
Isolation and IDs, app factories and production-like settings, factories and seeding.

### 4. Database (High)
Awaited database assertions that check the changed values.

### 5. Background Work (High)
Job outcomes, commands and scheduled work, workflows, background tasks.

### 6. Time (Medium)
Time travel, and what it moves.

## Rules

| Rule | Category | Impact |
|------|----------|--------|
| `fake-bind-before-use` | Fakes | CRITICAL |
| `fake-queue-vs-sync` | Fakes | HIGH |
| `fake-stacked-fakes` | Fakes | HIGH |
| `fake-http-client-strict` | Fakes | HIGH |
| `fake-mail-sent-vs-queued` | Fakes | MEDIUM |
| `fake-storage-and-flags` | Fakes | MEDIUM |
| `http-real-login-vs-acting-as` | HTTP | CRITICAL |
| `http-api-tokens` | HTTP | CRITICAL |
| `http-authorization-matrix` | HTTP | CRITICAL |
| `http-exhaustive-assertions` | HTTP | HIGH |
| `http-validation-assertions` | HTTP | HIGH |
| `http-error-assertions` | HTTP | HIGH |
| `setup-isolation-and-ids` | Setup | HIGH |
| `setup-app-factories-and-config` | Setup | HIGH |
| `setup-factories-and-seeding` | Setup | MEDIUM |
| `db-assertions-awaited-and-specific` | Database | HIGH |
| `bg-assert-job-outcomes` | Background Work | HIGH |
| `bg-commands-ticks-and-schedule` | Background Work | MEDIUM |
| `bg-workflows` | Background Work | MEDIUM |
| `bg-background-tasks` | Background Work | MEDIUM |
| `time-travel` | Time | MEDIUM |

## Usage

```
Review these Laravel for Rust tests for ones that pass while the app is broken
Write tests for this Laravel for Rust handler, including authorization
Why does my queue fake record nothing?
```

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-rust-testing
```

## License

MIT
