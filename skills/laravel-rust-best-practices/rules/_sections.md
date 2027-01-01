# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Data (data)

**Impact:** CRITICAL
**Description:** Eager loading, relationship counts, deterministic pagination, chunking, transactions, typed queries and raw SQL, fill-struct writes, indexes and migrations, and loading only what is needed.

## 2. Authorization (auth)

**Impact:** CRITICAL
**Description:** Authorizing every record action, scoping nested routes, hiding other tenants' records, two-factor on every login path, and personal access token scopes.

## 3. Architecture (arch)

**Impact:** HIGH
**Description:** Resource handlers and sub-resources, typed configuration sections, container services, and plain functions for domain actions.

## 4. HTTP (http)

**Impact:** HIGH
**Description:** Input structs and extractors, partial updates, errors with a status, responses that send only what is needed, and middleware placement.

## 5. Runtime (run)

**Impact:** HIGH
**Description:** Concurrent and blocking work, background tasks versus queues, the HTTP client, and the application clock.

## 6. Background Work (jobs)

**Impact:** HIGH
**Description:** Job payloads, retries and idempotency, the scheduler, and events and listeners.

## 7. Operations (ops)

**Impact:** MEDIUM
**Description:** Logging and tracing, Cargo features for drivers, the cache and its locks, and deployment.
