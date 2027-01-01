# Laravel for Rust Best Practices

Best practices for apps built with [Laravel for Rust](https://laravel.com/rust) (`laravel-rust` 0.7.x): the mistakes that compile and still behave wrongly (plus a few configuration and deploy mistakes), and the version to write. 32 rules across 7 categories.

**Version:** 1.5.0 (January 2027)

**Targets:** `laravel-rust` 0.7.x; every Rust example compiles against 0.7.0 (Rust 1.100), and rules say which claims were tested

## Overview

Laravel for Rust's compiler catches a lot: validated input structs that do not say who may submit them, extractors in the wrong order, required columns missing from `create!`. This skill covers what it does not catch. Each of these compiles; the rules say which were tested on 0.7.0:

- Reading a relationship that was not eager loaded panics, and the handler returns `500`
- `#[validate(authenticated)]` on an update form lets any logged-in user edit any record
- A password reset that ends in `auth.login(&user)` signs in a user with two-factor authentication without the code
- A personal access token made without `.scopes(..)` can do everything its owner can, and keeps working after a password change
- A nested route without `scope_bindings()` serves another user's record with `200`, and so does a scoped one whose parent parameter is named after neither the parent model nor the child's `belongs_to`
- An `Option` field in a PATCH form clears that column when the client leaves it out
- `request.parse()` skips the struct's validation rules (and, per the source, its authorization check)
- An error type without `#[derive(Status)]` becomes a `500` server error
- `props! { post }` sends every column of the model to the browser by default
- `std::env::var` ignores the test's settings, and a missing key is a `500` instead of a boot error
- An HTTP `500` from another service comes back as `Ok` until `ensure_successful`
- Background tasks are not retried or kept across a restart, and may not have run when the request returns
- `SystemTime::now()` does not move with `app.travel`, so a test that travels in time does not affect that code
- `post.tags().delete()` deletes the tags, not the links
- `CACHE_STORE=redis` without the `redis` feature boots, then fails on the first cache call

A new app also ships nine skills in `.agents/skills/` that describe how the framework works, including `upgrading-laravel-rust` for moving to a new release (from 0.5.x, it follows the v0.6.0 and v0.7.0 sections of the upgrade guide); this skill complements them. For a security audit use `laravel-rust-audit`, for porting from Laravel PHP `laravel-php-to-rust`, and for the Rust language itself `rust-for-laravel-developers`.

## Categories

### 1. Data (Critical)
Eager loading, counts, pagination order, chunking, transactions, typed queries and raw SQL, fill-struct writes, indexes and migrations, loading only what is needed.

### 2. Authorization (Critical)
Policies for every record action, scoped nested routes, hiding other tenants' records, two-factor on every login path, personal access token scopes.

### 3. Architecture (High)
Resource handlers and sub-resources, typed config sections, container services and plain functions.

### 4. HTTP (High)
Input extractors, partial updates, errors with a status, responses with only the needed fields, middleware placement.

### 5. Runtime (High)
Concurrent and blocking work, background tasks versus queues, the HTTP client, the application clock.

### 6. Background Work (High)
Job retries, idempotency and payloads, the scheduler, events and listeners.

### 7. Operations (Medium)
Logging and tracing, Cargo features for drivers, cache and locks, deployment.

## Rules

| Rule | Category | Impact |
|------|----------|--------|
| `data-eager-load` | Data | CRITICAL |
| `data-transactions` | Data | CRITICAL |
| `data-typed-queries-and-raw-sql` | Data | CRITICAL |
| `data-writes-with-fill-structs` | Data | CRITICAL |
| `data-pagination-order` | Data | HIGH |
| `data-relationship-counts` | Data | HIGH |
| `data-chunk-large-sets` | Data | HIGH |
| `data-indexes-and-migrations` | Data | HIGH |
| `data-select-only-needed` | Data | MEDIUM |
| `auth-authorize-records` | Authorization | CRITICAL |
| `auth-two-factor-on-every-login` | Authorization | CRITICAL |
| `auth-personal-access-token-scopes` | Authorization | HIGH |
| `arch-resource-handlers` | Architecture | HIGH |
| `arch-config-sections` | Architecture | HIGH |
| `arch-container-services` | Architecture | HIGH |
| `http-input-structs` | HTTP | HIGH |
| `http-partial-updates` | HTTP | HIGH |
| `http-errors-with-status` | HTTP | HIGH |
| `http-responses-send-only-needed` | HTTP | HIGH |
| `http-middleware-placement` | HTTP | MEDIUM |
| `run-concurrent-work` | Runtime | HIGH |
| `run-blocking-work` | Runtime | HIGH |
| `run-background-vs-queue` | Runtime | HIGH |
| `run-http-client` | Runtime | HIGH |
| `run-time-and-clock` | Runtime | MEDIUM |
| `jobs-payloads-retries-idempotency` | Background Work | HIGH |
| `jobs-thin-schedule` | Background Work | MEDIUM |
| `jobs-events-and-listeners` | Background Work | MEDIUM |
| `ops-logging-and-tracing` | Operations | MEDIUM |
| `ops-cargo-features-and-drivers` | Operations | MEDIUM |
| `ops-cache-and-locks` | Operations | MEDIUM |
| `ops-deploy-checklist` | Operations | MEDIUM |

## Usage

```
Review this Laravel for Rust handler module for bugs that compile
Write a PATCH endpoint for posts in Laravel for Rust
Why does my Laravel for Rust list page return 500?
```

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-rust-best-practices
```

## License

MIT
