# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Data (data)

**Impact:** CRITICAL
**Description:** Updates that write only what changed, defaulted columns, writes that skip hooks, transactions and what waits for the commit, eager loading, grouped OrWhere conditions, sort allow-lists, nullable columns and aggregates, chunking while writing, and pagination links.

## 2. Authorization (auth)

**Impact:** CRITICAL
**Description:** Nested routes scoped through the parent, form authorization that runs only through r.Validate, Exists rules that are not ownership, abilities guests can pass, two-factor codes on every path that signs a user in, the login form's email and throttle, and personal access token scopes.

## 3. Architecture (arch)

**Impact:** HIGH
**Description:** Settings read once in services.New, and services that hold no per-request values.

## 4. HTTP (http)

**Impact:** HIGH
**Description:** Partial updates with validation.Sometimes, errors with a status, response structs instead of models, shared Inertia props, middleware order around auth.Session, signed URLs, and no writes on GET.

## 5. Runtime (run)

**Impact:** HIGH
**Description:** Work after the response with r.Background, the HTTP client's status, timeouts and retries, and the application clock.

## 6. Background Work (jobs)

**Impact:** HIGH
**Description:** Job retries, missing models, stable job names, listener errors, workflow replay, and the scheduler's time zone, task names and locks.

## 7. Operations (ops)

**Impact:** MEDIUM
**Description:** Debug mode and error messages, the shared cache store, the deploy checklist, key rotation, file paths, private files, frontend assets, and logging.
