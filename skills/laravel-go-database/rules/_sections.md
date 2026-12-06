# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Indexes (index)

**Impact:** CRITICAL
**Description:** Indexes on foreign key columns, unique indexes for uniqueness under concurrency, building indexes on live tables without blocking writes, composite column order, expression indexes, JSONB containment with GIN, and partial indexes.

## 2. Locking and Concurrency (lock)

**Impact:** CRITICAL
**Description:** Checking and changing a value in one statement, locking rows in one order and retrying deadlocks and serialization failures, and claiming rows for workers with SkipLocked.

## 3. Schema Changes (migrate)

**Impact:** CRITICAL
**Description:** Lock timeouts for migrations, column changes that do not rewrite the table and batched backfills, NOT VALID constraints validated in a separate migration, and dropping columns only after no running code reads them.

## 4. Queries (query)

**Impact:** HIGH
**Description:** Date ranges instead of date functions, cursor pagination for deep pages, aggregates in the database, bulk inserts and upserts, full-text search instead of like, and Exists instead of Count.

## 5. Column Types (types)

**Impact:** HIGH
**Description:** Decimal columns for money, timestamps and the session time zone, and validation that matches column lengths and enum values.

## 6. Connections and Caching (conn)

**Impact:** HIGH
**Description:** Pool sizes across processes, statement timeouts, read replicas and stale reads, and forgetting cached query results after the commit.

## 7. Diagnosing (diag)

**Impact:** MEDIUM
**Description:** Reading EXPLAIN (ANALYZE, BUFFERS) of the SQL the code builds, and logging slow queries with a query listener.
