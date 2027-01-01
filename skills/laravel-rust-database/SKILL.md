---
name: laravel-rust-database
description: "PostgreSQL database practices for apps built with Laravel for Rust (the laravel-rust crate, 0.7.x). Use when writing or reviewing queries, indexes, migrations on live tables, locking and concurrent writes, column types, connection pools, statement timeouts, read replicas or cached query results, or when diagnosing a slow query with EXPLAIN. Each rule shows the common version and the version to write, with what a test on laravel-rust 0.7.0 and PostgreSQL 18 showed: lost updates and double claims between connections, writes applied twice by the retry after a lost connection, deadlocks, queries queued behind ALTER TABLE, plans that scan because of the SQL the builder sends (is_today, contains, relationship aggregate sorts), parameter-limit errors, ip_address columns that became inet. Builds on laravel-rust-best-practices, laravel-rust-audit and laravel-rust-testing. Not for Laravel on PHP (laravel-database-optimization) or Laravel for Go (laravel-go-database)."
license: MIT
metadata:
  author: AsyrafHussin
  version: "1.4.0"
  laravelRustVersion: "0.7.x (tested 0.7.0)"
  postgresqlVersion: "18 (tested 18.7)"
  rustVersion: "1.99+"
---

# Laravel for Rust Database

PostgreSQL practices for apps built with [Laravel for Rust](https://laravel.com/rust) (`laravel-rust` 0.7.x). Contains 31 rules across 7 categories. Every Rust example compiles against `laravel-rust` 0.7.0, and each "Tested on laravel-rust 0.7.0 on PostgreSQL 18" note records what a test showed: plan nodes from `EXPLAIN (ANALYZE, FORMAT JSON)` after `ANALYZE`, errors, row counts and lock waits measured with several connections.

**Version 1.4.0 (January 2027).** Laravel for Rust is in beta; check APIs against the docs bundled with the version you install (`~/.cargo/registry/src/*/laravel-rust-<version>/docs`, with the version from `Cargo.lock`). To upgrade from 0.5.x, follow the v0.6.0 and v0.7.0 sections of the upgrade guide (`docs/upgrade.md`, or the `upgrading-laravel-rust` skill a new app ships). Among the 0.6.0 and 0.7.0 changes these rules cover: `table.ip_address(..)` creates an `inet` column on PostgreSQL, which a `String` field cannot read (`type-ip-address-inet`); `json_contains` can use a GIN index (`type-jsonb-with-gin`); models sort and filter by a relationship's `sum`, `avg`, `min` and `max` (`query-relationship-aggregate-order`); `lock_for_no_key_update` lets inserts of child rows through a row lock (`lock-read-modify-write`); and query listeners report the app's line for model queries (`diag-explain-built-queries`). From 0.5.0, still current: when the connection drops, Laravel runs a query once more on a new connection, writes included, except inside a transaction or for a cursor, so a write that had already committed can be applied twice (`lock-read-modify-write`, `type-decimal-for-money`), and a pooled connection idle for more than one second is pinged before reuse (`ops-pool-size`). From 0.4.0: `cursor_paginate` sends a row comparison that seeks a composite index when two or more order columns all sort in the same direction, `Decimal::round` rounds halfway values away from zero, `fresh` and `refresh` read from the writer, and `db::in_transaction()` reports an open transaction. The SQL the builder generates can change between releases: re-check plans after an upgrade (`diag-explain-built-queries`).

## When to Apply

- Writing a query that runs on a large or busy table, or a write that depends on what was read
- Adding an index, or a migration that changes a table that already has data
- Choosing column types for money, JSON or text
- Configuring the connection pool, timeouts or read replicas
- A request or job is slow and you need to find the query and why

## How This Skill Fits

A new app ships `database-and-models` in `.agents/skills/`, which describes models, queries and migrations. This skill builds on these rules from other skills in this collection; read them first, and the rules here point back to them where they extend them:

- `laravel-rust-best-practices`: `data-eager-load` (N+1 and `with`), `data-transactions` (what waits for the commit), `data-chunk-large-sets` (`chunk_by_id`), `data-pagination-order` (a unique order for every paginator), `data-indexes-and-migrations` (foreign keys are not indexes, unique indexes behind `first_or_create` and `upsert`, `.online()` for `CREATE INDEX CONCURRENTLY`, never edit a migration that ran), `data-writes-with-fill-structs` (`+=` increments, bulk writes skip events), `data-select-only-needed` (`exists`, `pluck`, projections), `data-relationship-counts` (`with_count`), `data-typed-queries-and-raw-sql` (bound raw SQL, allow-listed sort columns), `ops-cache-and-locks` (`remember`, stampedes, lock release)
- `laravel-rust-audit`: `input-raw-sql` (injection through `AssertSqlSafe`)
- `laravel-rust-testing`: `db-assertions-awaited-and-specific`

This skill adds how PostgreSQL runs the SQL the builder sends, concurrency between connections, and changing live tables. Some rules restate a point from those rules where the database behaviour depends on it (`query-bulk-writes` on events, `query-large-table-pagination` on paginators, `schema-online-index-retries` on `.online()`, `ops-cache-invalidate-after-commit` on after-commit work).

The concurrency rules were tested with several connections on committed data in a separate database, because a test that refreshes the database runs in one uncommitted transaction that other connections cannot see (`setup-isolation-and-ids` in `laravel-rust-testing`). In the "Tested" notes, values are assertions of the lab's tests unless marked as observed.

The examples assume these app models (each with `created_at` and `updated_at`): `User` (the starter's), `Post` (`user_id`, `title`, `body`, `status`, `views`, `published_at`), `Account` (`user_id`, `balance: Decimal`), `Order` (`user_id`, `total: Decimal`, `status`, `placed_at`), `Export` (`name`, `started_at`, `worker`), `Product` (`name`, `attributes` as `jsonb`), `Article` (`title`, `body`) and `Widget` (`name`).

## Rule Categories by Priority

| Priority | Category | Impact | Prefix |
|----------|----------|--------|--------|
| 1 | Locking and Concurrency | CRITICAL | `lock-` |
| 2 | Queries | HIGH | `query-` |
| 3 | Indexes | HIGH | `index-` |
| 4 | Schema Changes | HIGH | `schema-` |
| 5 | Diagnosing | HIGH | `diag-` |
| 6 | Column Types | MEDIUM | `type-` |
| 7 | Connections and Operations | MEDIUM | `ops-` |

## Quick Reference

### 1. Locking and Concurrency (CRITICAL)

- `lock-read-modify-write` - Positive amounts, owner-scoped rows, and `lock_for_no_key_update` (or `lock_for_update`) or a conditional `update!` with `-=`, in a transaction; a plain read lets two requests pass the same check, and outside a transaction the retry after a lost connection can apply the write twice
- `lock-skip-locked-claims` - `skip_locked` inside the transaction that marks the row; outside it, two workers claim the same row
- `lock-order-and-deadlocks` - Lock all rows in one query ordered by id; `transaction_with_attempts` retries the rest
- `lock-bounded-waits` - `no_wait` or `SET LOCAL lock_timeout`, SQLSTATE `55P03`; keep slow work out of locking transactions
- `lock-serializable-retries` - `SET TRANSACTION ISOLATION LEVEL SERIALIZABLE` first, with `transaction_with_attempts`, outside any other transaction (`db::in_transaction()`), for limits across rows

### 2. Queries (HIGH)

- `query-dates-as-ranges` - `is_today()` and `date()` send a `::date` cast, which a plain index on the column did not serve as a range; use `ge`/`lt` on the column
- `query-subqueries-not-id-lists` - `is_in(query.select_column(..))` or `has_where`, not `pluck` then `is_in(&ids)`
- `query-bulk-writes` - `Model::insert(rows)` in chunks sized from the bindings per row (65,535 parameters per statement)
- `query-large-table-pagination` - No count on every page; since 0.4.0, `cursor_paginate` ordered by two columns in the same direction sends a row comparison that seeks an index on those columns; mixed directions bound only the first column
- `query-full-text-search` - `db::search` with a `full_text` index on exactly the same columns and language; `websearch()` for user input
- `query-relationship-aggregate-order` - `.has(..)` before sorting by a relationship's `avg`, `min` or `max` (`NULL` sorts first in `desc`); an index on the child's foreign key and the aggregated column

### 3. Indexes (HIGH)

- `index-composite-order` - Equality columns first, then the sort columns, ending with `id`
- `index-partial` - A partial index for the small hot subset, built online
- `index-expression-lower` - A unique index on `lower(email)`, queried with `db::raw!("lower(email) = lower({email})")`
- `index-trigram-for-contains` - `contains`/`starts_with` send `::text ilike`; a `pg_trgm` GIN (or GiST) index can serve them

### 4. Schema Changes (HIGH)

- `schema-lock-timeout-in-migrations` - `SET LOCAL lock_timeout` first in migrations on busy tables
- `schema-table-rewrites` - A nullable column without a default and a constant default kept the table's file in the tests; a per-row default and `integer` to `big_integer` rewrote it
- `schema-backfill-in-batches` - `&Connection` migrations, batches by id, a rerun skips filled rows
- `schema-constraints-not-valid` - `ADD CONSTRAINT ... NOT VALID`, then `VALIDATE CONSTRAINT` in a later migration
- `schema-deploy-order-for-columns` - Remove the model field one release before dropping the column
- `schema-online-index-retries` - Before an online build of a standalone index, drop an invalid index a failed run left on that table

### 5. Diagnosing (HIGH)

- `diag-explain-built-queries` - `db::listen` for slow queries; `EXPLAIN` the `to_sql()` text with its bindings, not a hand-written query
- `diag-analyze-after-bulk-loads` - `ANALYZE` the tables an import filled before querying them; for a GIN index whose pending list hurts queries, `VACUUM` or `gin_clean_pending_list`

### 6. Column Types (MEDIUM)

- `type-decimal-for-money` - `decimal(total, places)` and `Decimal`, never `double` and `f64`; a unique reference so a repeated insert records a payment once
- `type-jsonb-with-gin` - `jsonb` with `.algorithm("gin")`, queried with `json_contains` on the whole column (a GIN index serves it since 0.7.0), not `->` path comparisons
- `type-string-length` - `max_length` matching the `string` column's 255, or `text`
- `type-ip-address-inet` - `IpAddr` fields for `ip_address` columns (`inet` on PostgreSQL since 0.6.0); `<<=` with a GiST `inet_ops` index for network lookups

### 7. Connections and Operations (MEDIUM)

- `ops-pool-size` - Every pool of every process under each server's `max_connections`; slow calls in queued jobs, not in transactions; `acquire_timeout`; idle connections pinged after one second
- `ops-statement-timeout` - `.initialize("SET statement_timeout = ..")` on the connection, not a one-off `SET`
- `ops-read-replicas` - `PreventStaleDatabaseReads` for read-your-writes across requests; `use_write_connection` for reads that decide
- `ops-cache-invalidate-after-commit` - `db::after_commit` to forget cached query results; it narrows the stale window, it does not close it

## Reviewing Database Code

1. **Explain the hot queries**: for each list, search and dashboard query on a large table, run the `explain` helper from `diag-explain-built-queries` on a copy of production data after `ANALYZE` (for builder queries `to_sql()` represents; a paginator adds its own conditions when it runs)
2. **Search for these patterns.** A match is a place to read, not a finding

| Search for | What to confirm | Rule |
|---|---|---|
| A read, an `if` on its value, then `update!` of the same row | `lock_for_no_key_update` or `lock_for_update` in the transaction, or the condition in a single `update!` in a transaction | `lock-read-modify-write` |
| A write that must happen once (`-=`, `+=`, an insert of a payment or order) | A unique key the server trusts under a unique index, written so a repeat is a no-op (`insert_or_ignore`, or `first_or_create` with the user in the lookup); a transaction only stops Laravel's own retry | `lock-read-modify-write`, `type-decimal-for-money` |
| `skip_locked()` | The query and the write that claims the row are in one `db::transaction` | `lock-skip-locked-claims` |
| Two or more `lock_for_update` reads in one transaction | One query ordered by id, and `transaction_with_attempts` | `lock-order-and-deadlocks` |
| `lock_for_update` in request handlers; HTTP calls, mail or sleeps inside `db::transaction` | `no_wait` or `lock_timeout`; slow work after the commit | `lock-bounded-waits`, `ops-pool-size` |
| `count()` followed by `create!` to enforce a limit | `SERIALIZABLE` with `transaction_with_attempts`, or a parent-row lock | `lock-serializable-retries` |
| `is_today`, `is_before_today`, `is_after_today`, `.date()`, `.year()` in filters on large tables | A `ge`/`lt` range on the column | `query-dates-as-ranges` |
| `pluck(..)` whose result goes into `is_in(..)` | `select_column` subquery or `has_where` | `query-subqueries-not-id-lists` |
| `create!` inside a loop over imported rows; one `insert` of a whole file | `insert` in chunks sized from the bindings per row | `query-bulk-writes` |
| `paginate` on large tables; deep `for_page` pages | `simple_paginate` to skip the count; `cursor_paginate` with an index on its order columns for deep pages; `reltuples` for rough totals | `query-large-table-pagination` |
| `contains`, `starts_with`, `like` on large text columns | A trigram index, or `db::search` with a matching `full_text` index | `index-trigram-for-contains`, `query-full-text-search` |
| New list queries; single-column indexes beside multi-column filters | A composite index in equality-then-sort order | `index-composite-order` |
| Email or username lookups and uniqueness | A `lower(..)` unique index and the same expression in the query | `index-expression-lower` |
| `json_contains` and `->` paths in filters; `table.json(..)` | `jsonb`, a GIN index, and `json_contains` on the whole column | `type-jsonb-with-gin` |
| `.avg(`, `.min(`, `.max(` of a relationship in `order_by` | `.has(..)` on the relationship; an index on the child's foreign key and column | `query-relationship-aggregate-order` |
| `ip_address` in migrations; `String` fields for IP addresses | `IpAddr` fields; `<<=` and a GiST index for network checks | `type-ip-address-inet` |
| `alter(` in a migration on an existing large table | `SET LOCAL lock_timeout`; no rewrite; a nullable column plus batches | `schema-lock-timeout-in-migrations`, `schema-table-rewrites` |
| `UPDATE` of a whole table in a migration | A non-transactional migration with batches | `schema-backfill-in-batches` |
| `table.check(..)` or new foreign keys on existing tables | `NOT VALID`, then `VALIDATE CONSTRAINT` | `schema-constraints-not-valid` |
| `drop_column`, `rename_column` | The running release no longer declares or reads the column | `schema-deploy-order-for-columns` |
| `CREATE INDEX` and standalone `index(..).online()` on tables with data | An `&Connection` migration that drops an invalid leftover index first | `schema-online-index-retries`, `index-composite-order` |
| `double`, `float` and `f64` for amounts | `decimal` and `Decimal` | `type-decimal-for-money` |
| `string(..)` columns filled from input | `max_length` that fits the column | `type-string-length` |
| `DB_MAX_CONNECTIONS`, `max_connections(..)`; `SET statement_timeout` | All pools of all processes under each server's limit; `initialize` on each pool | `ops-pool-size`, `ops-statement-timeout` |
| `DB_READ_HOSTS` | `PreventStaleDatabaseReads`; writer reads for decisions | `ops-read-replicas` |
| `cache::forget` next to writes | Called through `db::after_commit` | `ops-cache-invalidate-after-commit` |
| Imports, seeders and backfills followed by queries | `ANALYZE` on the filled tables (statistics); GIN pending-list cleanup only if it affects queries | `diag-analyze-after-bulk-loads` |

3. **Report each finding** with the file and line, what happens (the plan node, the error, or the data affected), the rule, and the fix from the rule's Correct example.

## How to Use the Rules

Read individual rule files for the explanation and examples:

```
rules/lock-read-modify-write.md
rules/query-dates-as-ranges.md
rules/schema-lock-timeout-in-migrations.md
```

Each rule file contains:
- Why it matters, with quotes from the docs bundled with `laravel-rust` 0.7.0
- The common version, and what it did on PostgreSQL 18 (tested where noted)
- The version to write

## References

- [Laravel for Rust](https://laravel.com/rust)
- [Laravel for Rust documentation](https://laravel.com/rust/docs)
- [laravel/rust skeleton](https://github.com/laravel/rust)
- [laravel-rust on crates.io](https://crates.io/crates/laravel-rust)
- [PostgreSQL 18 documentation](https://www.postgresql.org/docs/18/)

## Full Compiled Document

For the complete guide with all rules expanded: `AGENTS.md`
