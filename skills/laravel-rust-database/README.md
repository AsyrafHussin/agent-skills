# Laravel for Rust Database

PostgreSQL practices for apps built with [Laravel for Rust](https://laravel.com/rust) (`laravel-rust` 0.7.x): how PostgreSQL runs the SQL the builder sends, what happens between concurrent connections, and how to change tables that hold data. 31 rules across 7 categories.

**Version:** 1.4.0 (January 2027)

**Targets:** `laravel-rust` 0.7.x and PostgreSQL 18; every Rust example compiles against 0.7.0 (Rust 1.100), and every "Tested" note comes from a test on laravel-rust 0.7.0 with PostgreSQL 18.7 (asserted unless marked as observed). MySQL and MariaDB were not tested; where their behaviour differs, the rules quote the framework docs

## Overview

Each of these was observed on laravel-rust 0.7.0 with PostgreSQL 18:

- Two concurrent withdrawals of 80.00 from 100.00 both succeeded when the balance was read without `lock_for_update`
- A conditional decrement outside a transaction, whose answer was lost after the commit, was run again on a new connection and took the amount twice; inside `db::transaction` it was not retried
- `skip_locked()` outside a transaction let two workers claim the same row
- Transfers locking two accounts in opposite orders failed with `deadlock detected`
- `is_today()` compiled to `"orders"."placed_at"::date = $1`, applied as a row-by-row filter, so the count read every row despite an index on `placed_at`
- `contains` and `starts_with` compiled to `::text ilike`, which a B-tree index did not serve for the tested patterns; a `pg_trgm` GIN index did
- A `->>` path comparison on a `jsonb` column did not use its GIN index; `json_contains` on the whole column did (since 0.7.0)
- Sorting users by their posts' average put users with no posts first, and without an index on `posts.user_id` the subquery read all posts once per user
- A `String` model field failed to read an `ip_address` column, which 0.6.0 made `inet` on PostgreSQL
- `cursor_paginate` ordered by two columns, at a cursor 99,980 rows deep, read 21 index rows through a row comparison (0.3.x read every row before the cursor); an offset page at the same depth read 100,000
- An `is_in` list of 70,000 IDs failed with `value too large to transmit`
- Without `lock_timeout`, an `ALTER TABLE` waiting behind a long transaction made a plain `SELECT` wait 4.5 s
- Dropping a column the running model still declared failed every query that loaded that model
- A failed concurrent unique index build left an invalid index, and the rerun failed with `already exists`
- A one-off `SET statement_timeout` reached one connection of the pool
- Without `PreventStaleDatabaseReads`, the request after a save read the old title from the replica
- Forgetting a cached value before the commit left the old value cached after it

A new app also ships `database-and-models` in `.agents/skills/`. Topics covered by `laravel-rust-best-practices` (eager loading, transactions, chunking, pagination order, foreign-key and online indexes, atomic increments), `laravel-rust-audit` (raw SQL injection) and `laravel-rust-testing` (database assertions) are the base this skill builds on; `SKILL.md` lists the rules and where these rules extend them.

## Categories

### 1. Locking and Concurrency (Critical)
Row locks for read-modify-write (no-key locks), skip_locked claims, lock order and deadlocks, bounded lock waits, SERIALIZABLE with retries.

### 2. Queries (High)
Date ranges, subqueries instead of ID lists, bulk writes in chunks, pagination on large tables, full-text search, sorts by relationship aggregates.

### 3. Indexes (High)
Composite column order, partial indexes, lower(email) expression indexes, trigram indexes.

### 4. Schema Changes (High)
lock_timeout, table rewrites, batched backfills, NOT VALID constraints, deploy order for columns, invalid leftovers from online index builds.

### 5. Diagnosing (High)
db::listen for slow queries, EXPLAIN of the builder's SQL, ANALYZE after bulk loads.

### 6. Column Types (Medium)
decimal for money, jsonb with GIN, string lengths and validation, inet for IP addresses.

### 7. Connections and Operations (Medium)
Pool size, statement timeouts, read replicas, cache invalidation after commit.

## Rules

| Rule | Category | Impact |
|------|----------|--------|
| `lock-read-modify-write` | Locking and Concurrency | CRITICAL |
| `lock-skip-locked-claims` | Locking and Concurrency | CRITICAL |
| `lock-bounded-waits` | Locking and Concurrency | HIGH |
| `lock-order-and-deadlocks` | Locking and Concurrency | HIGH |
| `lock-serializable-retries` | Locking and Concurrency | HIGH |
| `query-bulk-writes` | Queries | HIGH |
| `query-dates-as-ranges` | Queries | HIGH |
| `query-full-text-search` | Queries | HIGH |
| `query-large-table-pagination` | Queries | HIGH |
| `query-subqueries-not-id-lists` | Queries | HIGH |
| `query-relationship-aggregate-order` | Queries | MEDIUM |
| `index-composite-order` | Indexes | HIGH |
| `index-expression-lower` | Indexes | HIGH |
| `index-trigram-for-contains` | Indexes | HIGH |
| `index-partial` | Indexes | MEDIUM |
| `schema-backfill-in-batches` | Schema Changes | HIGH |
| `schema-deploy-order-for-columns` | Schema Changes | HIGH |
| `schema-lock-timeout-in-migrations` | Schema Changes | HIGH |
| `schema-table-rewrites` | Schema Changes | HIGH |
| `schema-constraints-not-valid` | Schema Changes | MEDIUM |
| `schema-online-index-retries` | Schema Changes | MEDIUM |
| `diag-explain-built-queries` | Diagnosing | HIGH |
| `diag-analyze-after-bulk-loads` | Diagnosing | MEDIUM |
| `type-decimal-for-money` | Column Types | HIGH |
| `type-ip-address-inet` | Column Types | MEDIUM |
| `type-jsonb-with-gin` | Column Types | MEDIUM |
| `type-string-length` | Column Types | MEDIUM |
| `ops-pool-size` | Connections and Operations | HIGH |
| `ops-cache-invalidate-after-commit` | Connections and Operations | MEDIUM |
| `ops-read-replicas` | Connections and Operations | MEDIUM |
| `ops-statement-timeout` | Connections and Operations | MEDIUM |

## References

- [Laravel for Rust documentation](https://laravel.com/rust/docs)
- [laravel-rust on crates.io](https://crates.io/crates/laravel-rust)
- [PostgreSQL 18 documentation](https://www.postgresql.org/docs/18/)
