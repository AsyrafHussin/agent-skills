# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Porting Method (port)

**Impact:** CRITICAL
**Description:** How to port a Laravel PHP app feature by feature against the docs bundled with the installed version, what is never discovered automatically, and which Laravel PHP packages and commands have no equivalent and what replaces them.

## 2. Data (data)

**Impact:** CRITICAL
**Description:** Eloquent models as Go structs, mass assignment and defaults, writes, queries and pagination, relationships without lazy loading, polymorphic type names, soft deletes and scopes, observers, transactions, migrations shared with the PHP app, factories and seeders.

## 3. HTTP (http)

**Impact:** HIGH
**Description:** Routes and handlers, form requests, typed input, responses and errors, middleware and sessions.

## 4. Authentication and Authorization (auth)

**Impact:** HIGH
**Description:** Logins and guards, built-in tokens in place of Sanctum, two-factor login and password confirmation in place of Fortify, gates and policies, password hashes, resets and verification.

## 5. Views (view)

**Impact:** MEDIUM
**Description:** Blade to Go templates, and Inertia props whose helpers changed meaning.

## 6. Application Services (app)

**Impact:** HIGH
**Description:** Config, env and services without facades or a global container; cache, storage, the HTTP client and processes; commands, logging and time.

## 7. Background Work (async)

**Impact:** HIGH
**Description:** Jobs and queues, events, listeners and the schedule, mail, notifications and broadcasting.

## 8. Tests (test)

**Impact:** HIGH
**Description:** Pest and PHPUnit tests ported to `go test` and `laraveltest`.

## 9. Deployment (deploy)

**Impact:** HIGH
**Description:** Shipping one binary with its runtime files, workers and scheduler instead of a PHP release directory.
