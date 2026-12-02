# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Fakes (fake)

**Impact:** CRITICAL
**Description:** The sync queue and the queue fake, installing fakes before the request, stacked fakes, sent versus queued mail, stray HTTP requests and processes, queued notifications, and faked disks.

## 2. HTTP (http)

**Impact:** CRITICAL
**Description:** Real logins versus ActingAs, API tokens, authorization for every actor, CSRF, AssertValid, followed redirects, exhaustive JSON and Inertia assertions, and checking the error behind a status.

## 3. Setup (setup)

**Impact:** HIGH
**Description:** IDs, one client per test, and state kept per application for parallel tests.

## 4. Database (db)

**Impact:** HIGH
**Description:** Asserting the right row, factories with the acting owner, and savepoint errors that point at app bugs.

## 5. Background Work (bg)

**Impact:** HIGH
**Description:** Job attempts, retries, Failed hooks and Retryable, background work's errors, the schedule and ticks.

## 6. Time (time)

**Impact:** MEDIUM
**Description:** The application clock, time travel and exact comparisons.
