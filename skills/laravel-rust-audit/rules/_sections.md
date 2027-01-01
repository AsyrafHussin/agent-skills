# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Audit Method (audit)

**Impact:** CRITICAL
**Description:** Recon, verdicts and severity, and proving findings with `#[laravel::test]`. Laravel for Rust's compiler already rejects some mistakes, so the method also says what not to report.

## 2. Access Control (access)

**Impact:** CRITICAL
**Description:** Record-level authorization, scoped route model binding, broadcast channel authorization, and signed or resume links. A logged-in user is not an authorized user, and nested routes bind the child by primary key without checking the parent.

## 3. Input and Queries (input)

**Impact:** CRITICAL
**Description:** Raw SQL built from user input, Axum extractors that skip Laravel's validation errors, file uploads named or typed by the client, shell commands and HTTP client URLs built with `format!`, and template filters that turn escaping off.

## 4. Data Exposure (data)

**Impact:** HIGH
**Description:** Models passed straight to Inertia props or `Json`, which serialize every column.

## 5. Authentication (auth)

**Impact:** HIGH
**Description:** Password checks outside the built-in login limit, registration, reset, verification and password confirmation without a limit, logins that skip the two-factor code, security settings without password confirmation, personal access tokens without scope checks, and email verification that does not gate what it claims to.

## 6. Configuration (config)

**Impact:** HIGH
**Description:** Debug mode and secrets, trusted proxies, CSRF exclusions, publicly cacheable responses, CORS with credentials, and removed global middleware.

## 7. Background Work (background)

**Impact:** HIGH
**Description:** Jobs, listeners and schedules in modules Rust never compiles, and workflows that are not safe to replay.

## 8. Runtime (runtime)

**Impact:** MEDIUM
**Description:** Blocking work on the async runtime, panics on user input, and ignored `Result`s.

## 9. Tests (test)

**Impact:** MEDIUM
**Description:** Fakes dropped before they intercept anything, and tests that depend on fixed IDs or the real clock.
