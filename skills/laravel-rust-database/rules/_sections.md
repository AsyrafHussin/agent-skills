# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Locking and Concurrency (lock)

**Impact:** CRITICAL
**Description:** Row locks for read-modify-write, claiming work rows with skip_locked, lock order and deadlock retries, bounded lock waits, and SERIALIZABLE transactions with retries.

## 2. Queries (query)

**Impact:** HIGH
**Description:** Date filters that use indexes, subqueries instead of ID lists, bulk inserts within the parameter limit, pagination on large tables, full-text search, and sorting by relationship aggregates.

## 3. Indexes (index)

**Impact:** HIGH
**Description:** Composite index column order, partial indexes, expression indexes on lower(email), and trigram indexes for contains and starts_with.

## 4. Schema Changes (schema)

**Impact:** HIGH
**Description:** lock_timeout in migrations, changes that rewrite the table, batched backfills, NOT VALID constraints, deploy order for dropped columns, and clearing invalid indexes left by failed online builds.

## 5. Diagnosing (diag)

**Impact:** HIGH
**Description:** Finding slow queries with db::listen, explaining the SQL the builder sends, and fresh statistics after bulk loads.

## 6. Column Types (type)

**Impact:** MEDIUM
**Description:** decimal for money, jsonb with GIN, string lengths that match validation, and inet for IP addresses.

## 7. Connections and Operations (ops)

**Impact:** MEDIUM
**Description:** Pool size and connections held across slow work, statement timeouts, read replicas and stale reads, and invalidating cached query results after the commit.
