# Laravel for Rust Audit

Security and correctness audit for [Laravel for Rust](https://laravel.com/rust) apps (the `laravel-rust` crate). 28 rules across 9 categories.

**Version:** 1.5.1 (January 2027)

**Targets:** `laravel-rust` 0.7.x; every Rust example compiles against 0.7.0 (Rust 1.100), and rules say which claims were tested

## Overview

New Laravel for Rust apps ship nine agent skills in `.agents/skills/` that teach agents how to write and upgrade the app. None of them audits it. This skill finds what the compiler lets through:
- Records any signed-in user can read, edit or delete
- Nested routes that return another user's records
- Broadcast channels any visitor can join, and signed links that trust the request body
- Raw SQL built from `?sort=`, shell commands and HTTP URLs built with `format!`, unescaped template output
- Models sent whole to Inertia props and JSON
- Password checks that skip the built-in login limit, logins that skip the two-factor code, security settings without password confirmation, token routes that never check scopes, and email verification that does not gate anything
- Debug mode, leaked keys, trusted proxies, CSRF exclusions, public cache headers, CORS with credentials and removed global middleware
- Jobs and listeners in files Rust never compiles, workflows unsafe to replay
- Blocking calls on the async runtime, panics on input, dropped `Result`s
- Test fakes dropped on the line they were created

Each rule has the incorrect code, what happened when it ran on 0.7.0, and the fix.

## Categories

### 1. Audit Method (Critical)
Recon with the bundled docs, `route:list --json` and clippy lints; a five-part gate with Confirmed, Needs validation and Hardening verdicts; proof with `#[laravel::test]`.

### 2. Access Control (Critical)
Authorize every record a handler reads or changes; scope nested route bindings; authorize broadcast channels; trust only what a signature covers.

### 3. Input and Queries (Critical)
No user input in `AssertSqlSafe`; Laravel's `Valid` and `Query` instead of Axum's extractors; uploads stored under random names with content checks; arguments instead of shell strings and `format!` URLs; template escaping kept on.

### 4. Data Exposure (High)
Send pages a shape, not a whole model.

### 5. Authentication (High)
Keep password checks behind the built-in login limit and limit registration, reset, verification and password confirmation; ask for the two-factor code on every login; confirm the password before security settings; check token scopes; make email verification gate what it claims to.

### 6. Configuration (High)
Debug off and keys out of Git; trust every proxy in front of the app, and only those; CSRF exclusions only for signed webhooks; no public cache headers on per-user responses; narrow CORS and the global safety middleware kept.

### 7. Background Work (High)
Declare every module that holds a job or listener; keep workflows safe to replay.

### 8. Runtime (Medium)
Keep blocking work off the runtime; return errors instead of panicking or dropping them.

### 9. Tests (Medium)
Bind every fake; no hardcoded IDs or real clock.

## Rules

| Rule | Category | Impact |
|------|----------|--------|
| `audit-recon` | Audit Method | CRITICAL |
| `audit-verdicts` | Audit Method | CRITICAL |
| `audit-prove-with-tests` | Audit Method | HIGH |
| `access-authorize-records` | Access Control | CRITICAL |
| `access-scope-nested-bindings` | Access Control | CRITICAL |
| `access-broadcast-channels` | Access Control | HIGH |
| `access-signed-urls` | Access Control | HIGH |
| `input-raw-sql` | Input and Queries | CRITICAL |
| `input-laravel-extractors` | Input and Queries | MEDIUM |
| `input-uploads` | Input and Queries | HIGH |
| `input-shell-and-http-urls` | Input and Queries | CRITICAL |
| `input-template-escaping` | Input and Queries | HIGH |
| `data-serialize-models` | Data Exposure | HIGH |
| `auth-throttle-login` | Authentication | HIGH |
| `auth-two-factor-and-password-confirmation` | Authentication | HIGH |
| `auth-personal-access-tokens` | Authentication | HIGH |
| `auth-verified-email` | Authentication | HIGH |
| `config-debug-and-secrets` | Configuration | HIGH |
| `config-trusted-proxies` | Configuration | HIGH |
| `config-csrf-exclusions` | Configuration | HIGH |
| `config-public-cache-headers` | Configuration | HIGH |
| `config-cors-and-global-middleware` | Configuration | HIGH |
| `background-declare-modules` | Background Work | HIGH |
| `background-workflow-replay` | Background Work | HIGH |
| `runtime-blocking-work` | Runtime | MEDIUM |
| `runtime-panics-and-ignored-results` | Runtime | MEDIUM |
| `test-bind-fakes` | Tests | MEDIUM |
| `test-deterministic` | Tests | MEDIUM |

## Usage

```
Audit this Laravel for Rust app
Security review src/http/handlers/posts.rs
Check this PR for authorization and data exposure
```

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-rust-audit
```

## License

MIT
