# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Fakes (fake)

**Impact:** CRITICAL
**Description:** Keeping fakes bound and installed before use, the sync queue versus the queue fake, stacked fakes, mail, the HTTP client, storage and feature flags.

## 2. HTTP (http)

**Impact:** CRITICAL
**Description:** Real logins, API tokens and scopes versus acting_as, the authorization matrix, exhaustive response and Inertia assertions, validation and error assertions.

## 3. Setup (setup)

**Impact:** HIGH
**Description:** Test isolation and IDs, app factories and production-like configuration, factories and seeding.

## 4. Database (db)

**Impact:** HIGH
**Description:** Database assertions that are awaited and check the changed values.

## 5. Background Work (bg)

**Impact:** HIGH
**Description:** Asserting job outcomes, commands, ticks and scheduled work, workflows, and background tasks.

## 6. Time (time)

**Impact:** MEDIUM
**Description:** Time travel, what it moves, and what it does not.
