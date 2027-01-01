# Laravel PHP to Laravel for Rust

Port a Laravel PHP (Laravel 13) app, or Laravel PHP habits, to [Laravel for Rust](https://laravel.com/rust) (the `laravel-rust` crate). 29 rules across 9 categories.

**Version:** 1.5.0 (January 2027)

**Targets:** `laravel-rust` 0.7.x; every Rust example compiles against 0.7.0 (Rust 1.100), and rules say which differences were tested

## Overview

Laravel for Rust keeps Laravel's ideas but not its PHP APIs, and its bundled docs never mention PHP. This skill maps each Laravel PHP concept to its Rust equivalent, lists the features with no equivalent and what replaces them, and flags the differences that compile but behave differently:
- A `PATCH` with `Option` fields clears every column the client left out
- Reading a relationship you did not load panics instead of querying
- `post.tags().delete()` deletes the tags themselves
- `abort(404)` without the `!` does not stop the handler
- A failed `Auth::attempt` is an error, not `false`
- Passing `Hash::make`'s result to `create!` as a string hashes it twice
- An HTTP `500` from an API is `Ok` without `ensure_successful`
- The schedule and the clock are UTC, and `'Y-m-d'` prints literally
- `inertia::lazy` is not PHP's `Inertia::lazy`
- `queue::fake();` written as a PHP-style statement fakes nothing, and `acting_as` skips the session
- A request that fails the CSRF token check is a `403` with an `X-CSRF-Error: token-mismatch` header, not PHP's `419`

## Categories

### 1. Porting Method (Critical)
Port feature by feature against the bundled docs, with the PHP tests; decide every missing feature up front.

### 2. Data (Critical)
Models, fill structs and PATCH writes, typed queries, eager loading, forward-only migrations, factories and seeders, soft deletes, scopes and observers.

### 3. HTTP (High)
Handler modules and `resource!`, input structs and rule names, extractors, responses and errors, function middleware and sessions.

### 4. Authentication and Authorization (High)
`Auth<User>` and marked pages, two-factor login and password confirmation instead of Fortify, personal access tokens instead of Sanctum, policies instead of gates, resets, hashing and verification.

### 5. Application Services (High)
Typed config sections and the container, cache, storage and the HTTP client, commands, `tracing` and UTC time.

### 6. Background Work (High)
Queueable jobs and their failure modes, listeners and the UTC schedule, mail transports, notifications and broadcasting.

### 7. Tests (High)
`#[laravel::test]`, assertions mapped from Pest and PHPUnit, fakes that must stay bound, and what `acting_as` skips.

### 8. Deployment (High)
A release binary, its runtime files, workers and the scheduler.

### 9. Views (Medium)
MiniJinja templates and Inertia prop helpers.

## Rules

| Rule | Category | Impact |
|------|----------|--------|
| `port-plan` | Porting Method | CRITICAL |
| `port-missing-features` | Porting Method | CRITICAL |
| `data-models` | Data | HIGH |
| `data-writes` | Data | CRITICAL |
| `data-queries` | Data | MEDIUM |
| `data-relationships` | Data | HIGH |
| `data-migrations` | Data | HIGH |
| `data-factories-seeders` | Data | MEDIUM |
| `data-soft-deletes-scopes-observers` | Data | HIGH |
| `http-routes-and-handlers` | HTTP | HIGH |
| `http-form-requests` | HTTP | HIGH |
| `http-handler-arguments` | HTTP | HIGH |
| `http-responses-errors` | HTTP | MEDIUM |
| `http-middleware-session` | HTTP | MEDIUM |
| `auth-guards-and-login` | Authentication and Authorization | HIGH |
| `auth-two-factor-and-password-confirmation` | Authentication and Authorization | HIGH |
| `auth-api-tokens` | Authentication and Authorization | HIGH |
| `auth-policies` | Authentication and Authorization | HIGH |
| `auth-passwords-verification` | Authentication and Authorization | HIGH |
| `app-config-env-container` | Application Services | HIGH |
| `app-cache-storage-http` | Application Services | HIGH |
| `app-console-logging-time` | Application Services | MEDIUM |
| `async-jobs-and-queues` | Background Work | HIGH |
| `async-events-and-scheduling` | Background Work | HIGH |
| `async-mail-notifications-broadcasting` | Background Work | HIGH |
| `test-pest-to-laravel-test` | Tests | HIGH |
| `deploy-release-binary` | Deployment | HIGH |
| `view-blade-to-templates` | Views | MEDIUM |
| `view-inertia` | Views | MEDIUM |

## Usage

```
Port this Laravel controller to Laravel for Rust
Convert our Eloquent models and migrations to Laravel for Rust
What replaces Sanctum, soft deletes and Horizon in Laravel for Rust?
```

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-php-to-rust
```

## License

MIT
