---
name: laravel-go-database
description: "Database performance and safety for apps built with Laravel for Go (go.laravel.com 0.7.x) on PostgreSQL. Use when adding indexes, writing migrations for live tables, writing queries that must stay fast as tables grow, handling concurrent writes (locks, deadlocks, work queues), choosing column types, sizing connection pools, using read replicas, caching query results, adding search, or reading EXPLAIN for slow queries. Each rule shows the common version (a scan past an index that does not fit, a migration that blocks writes or hangs, an oversold item, a deadlock, a duplicate row, a stale cache) and the version to write, with what a test on go.laravel.com v0.5.0 and PostgreSQL 18 measured. Builds on laravel-go-best-practices (N+1, transactions, chunking), laravel-go-audit and laravel-go-testing. Not for Laravel on PHP (use laravel-database-optimization) or Laravel for Rust (use laravel-rust-database)."
license: MIT
metadata:
  author: AsyrafHussin
  version: "1.4.0"
  laravelGoVersion: "0.7.x (tested 0.7.0)"
  goVersion: "1.27+"
  postgresqlVersion: "18 (tested 18.7)"
---

# Laravel for Go Database

Database performance and safety for apps built with [Laravel for Go](https://laravel.com/go) (`go.laravel.com` 0.7.x) on PostgreSQL. Contains 29 rules across 7 categories. Every Go example compiles against `go.laravel.com` v0.7.0, and each "Tested on go.laravel.com v0.7.0 on PostgreSQL 18" note records what a named test measured: plan node types, buffers and rows read, lock waits, errors and values.

**Version 1.4.0 (January 2027).** Laravel for Go is in beta, and a minor version before 1.0 may change the API and the SQL it writes; check APIs against the docs bundled with the version you install (`go list -m -f '{{.Dir}}/docs' go.laravel.com` prints their path), and re-check plans after an upgrade (the v0.6.0 and v0.7.0 sections of the bundled `docs/upgrade.md`, or the `upgrading-laravel-go` skill a new app ships in `.agents/skills/`). MySQL and MariaDB behave differently in places (no partial indexes, DDL that commits, other full-text modes); where a rule mentions them, it is from the docs and untested.

## When to Apply

- Adding indexes, or a migration that changes a table already in production
- Writing queries on tables that will grow: filters by date, pages, reports, search, imports
- Code where two requests or workers can touch the same rows: stock, balances, claims, unique values
- Choosing column types for money, times, text and fixed values
- Setting `DB_MAX_CONNECTIONS`, `DB_READ_HOSTS` or connection `Init` statements, or caching query results
- A page or job is slow and you need to find the query and read its plan

## How This Skill Fits

A new app ships a `database-and-models` skill in `.agents/skills/` that describes how models, queries and migrations work. This skill covers what makes them fast and safe on PostgreSQL. It builds on rules in the skills below and links to them; where it touches the same topic (`lock-check-and-write-in-one-statement` and `data-transactions-use-the-callback-ctx`, `conn-cache-forget-after-commit` and `data-side-effects-after-commit`, `query-bulk-inserts-in-one-statement` and `data-bulk-writes-skip-hooks`), the rule here adds the PostgreSQL behaviour, the measurements and the limits, and the other rule stays the reference for the general pattern:

- **laravel-go-best-practices**: N+1 queries and eager loading (`data-eager-load`); transactions and `LockForUpdate` with the callback's `ctx` (`data-transactions-use-the-callback-ctx`); side effects after the commit (`data-side-effects-after-commit`); atomic counters and `model.Update` (`data-update-not-save`); chunking while writing (`data-chunk-by-id-when-writing`); pagination order and links (`data-pagination-keep-filters`); sort allow-lists (`data-sort-allowlist`); writes that skip hooks (`data-bulk-writes-skip-hooks`); nullable columns and aggregates (`data-nullable-columns-and-aggregates`); the cache store (`ops-shared-cache-store`)
- **laravel-go-audit**: SQL injection through raw SQL (`input-raw-sql`) and column names from the request (`input-sort-and-column-names`)
- **laravel-go-testing**: database assertions (`db-assert-the-row-you-changed`), the test transaction and `db.ErrSavepointOpen` (`db-savepoint-open-is-an-app-bug`), factories (`db-factory-for-the-acting-user`)
- Related skills: `laravel-database-optimization` (Laravel on PHP), `laravel-rust-database` (Laravel for Rust)

## Rule Categories by Priority

| Priority | Category | Impact | Prefix |
|----------|----------|--------|--------|
| 1 | Indexes | CRITICAL | `index-` |
| 2 | Locking and Concurrency | CRITICAL | `lock-` |
| 3 | Schema Changes | CRITICAL | `migrate-` |
| 4 | Queries | HIGH | `query-` |
| 5 | Column Types | HIGH | `types-` |
| 6 | Connections and Caching | HIGH | `conn-` |
| 7 | Diagnosing | MEDIUM | `diag-` |

## Quick Reference

### 1. Indexes (CRITICAL)

- `index-foreign-key-columns` - `Constrained()` adds no index; index the foreign key (first in a composite) so lookups and cascades can use it
- `index-unique-under-concurrency` - `model.Unique` is a query; a unique index and `db.IsUniqueViolation` stop concurrent duplicates, and a write repeated by the lost-connection retry
- `index-online-without-transaction` - A plain index build blocks writes until the migration commits; `Online()` fails in a migration's transaction and, with `NoTransaction`, hangs under `migrate` on v0.7.0, so build concurrently from a command
- `index-composite-column-order` - Equality columns first, then the range or sort column
- `index-expression-indexes` - `ilike` and `lower(email)` skip a plain index; a unique index on `lower(email)` and `WhereRaw("lower(email) = lower(?)")`
- `index-jsonb-containment` - A GIN index on a `JSONB` column serves `WhereJSONContains` on the whole column (since v0.7.0), not a path such as `WhereEq("attributes->color", ..)`
- `index-partial-indexes` - Index only the rows a list reads, with `db.Exec` in a migration, and write the fixed condition as SQL so generic plans match it

### 2. Locking and Concurrency (CRITICAL)

- `lock-check-and-write-in-one-statement` - Read, check, write oversells; `WhereGe("stock", 1).Decrement` and check the count
- `lock-same-order-and-retry` - Lock rows in id order; `TransactionWithAttempts` at the outermost level retries deadlocks and serialization failures
- `lock-skip-locked-to-claim-work` - Workers claim the app's own rows with `SkipLocked` in a short transaction (the `database` queue driver already does this for jobs)

### 3. Schema Changes (CRITICAL)

- `migrate-set-lock-timeout` - `set local lock_timeout` so a migration that needs the table's strongest lock gives up waiting instead of holding up later queries indefinitely; `pg_blocking_pids` finds the blocker
- `migrate-avoid-table-rewrites` - Constant defaults need no rewrite; per-row defaults and most type changes rewrite; nullable column plus a batched backfill on the primary
- `migrate-constraints-not-valid-separately` - `not valid`, then `validate constraint` in a separate migration
- `migrate-columns-and-rolling-deploys` - Remove the field, then drop the column a deploy later: model queries name their columns, so a model with a dropped column's field fails every query that loads rows; a cached `select *` fails once in a transaction after a column is added

### 4. Queries (HIGH)

- `query-ranges-not-date-functions` - `WhereDate`, `WhereYear`, `WhereToday` wrap the column; use `WhereGe`/`WhereLt` ranges (UTC days in the example)
- `query-cursor-pagination-for-deep-pages` - `CursorPaginate` with an index on the order columns; offset pages read every skipped row
- `query-aggregate-in-the-database` - `Sum`, `GroupBy` and `SelectRaw` instead of loading rows to add up
- `query-bulk-inserts-in-one-statement` - `InsertMany`, or normalized, deduplicated `Upsert` batches of at most 65,535 bound parameters, instead of a `Create` per row
- `query-fulltext-search-not-like` - `search:"fulltext"` with `table.FullText`; `search:"text"` ran as a `Seq Scan` in the lab, also next to `fulltext` fields
- `query-exists-not-count` - `Exists` stops at the first row; `Count > 0` counts them all

### 5. Column Types (HIGH)

- `types-decimal-for-money` - `Decimal` columns and `numeric.Decimal`, rounded in code to the column's places; compare with `Equal` or `Cmp` (`==` no longer compiles)
- `types-timestamps-stay-utc` - No `timezone` in `DATABASE_URL`; compare with `WherePast` or bound Go times, not `now()`
- `types-string-length-matches-validation` - `rule.Max(255)` and `rule.In(..)` match `String` and `Enum` columns

### 6. Connections and Caching (HIGH)

- `conn-pool-size-per-process` - Every pool (per process, per replica, per named connection) that reaches a server, added up, stays under its usable budget: `max_connections` minus the reserved slots and other clients
- `conn-replicas-and-stale-reads` - `PreventStaleDatabaseReads` with `DB_READ_HOSTS` as a mitigation; `db.Writer` for reads that must be current
- `conn-statement-timeout` - `set statement_timeout` in `cfg.Database.Init`; behind a transaction-mode pooler, set it on the role instead
- `conn-cache-forget-after-commit` - `cache.Forget` in `db.AfterCommit`, not inside the transaction

### 7. Diagnosing (MEDIUM)

- `diag-explain-the-built-query` - `ToSQL`, then plain `EXPLAIN`; `explain (analyze, buffers)` in a rolled-back transaction, on a copy of the data unless the statement has no side effects
- `diag-log-slow-queries` - A `QueryListener` that logs successful slow queries with `slog`, never writes with the query's context

## Reviewing Database Code

1. **Find the slow and the risky queries first**: the slow-query log (`diag-log-slow-queries`), then plain `EXPLAIN` of each, and `EXPLAIN (ANALYZE, BUFFERS)` on a copy of the data unless the statement has no side effects (`diag-explain-the-built-query`)
2. **Search for these patterns.** A match is a place to read, not a finding

| Search for | What to confirm | Rule |
|---|---|---|
| `ForeignID(` in migrations | An index whose first column is the foreign key | `index-foreign-key-columns` |
| `model.Unique[`, `FirstOrCreate`, `UpdateOrCreate` | A unique index on the lookup columns; `db.IsUniqueViolation` handled after `model.Unique` and an insert (`FirstOrCreate` and `UpdateOrCreate` handle it themselves) | `index-unique-under-concurrency` |
| `table.Index(` / `.Unique(` in `schema.Alter` on large tables; `.Online()`; `NoTransaction` | Built concurrently outside `migrate`, or on a table nothing writes to yet | `index-online-without-transaction` |
| Composite `table.Index(` | Equality columns before range and sort columns | `index-composite-column-order` |
| `WhereLike(` with `false`; `lower(` in `WhereRaw` | An expression or trigram index, or normalized data | `index-expression-indexes` |
| `WhereJSONContains(`, `->` paths in `WhereEq` on big tables; `table.JSON(` | `JSONB`, a GIN index and `WhereJSONContains` on the whole column, with the path in the filter | `index-jsonb-containment` |
| Indexes on status or flag columns where one value is rare | A partial index | `index-partial-indexes` |
| `Find`/`First` then a check then `Update` in a transaction | A conditional single-statement write, or `LockForUpdate` | `lock-check-and-write-in-one-statement` |
| Transactions that update several rows of one table; money transfers | Rows locked in id order and checked; one row per write; `TransactionWithAttempts` at the top | `lock-same-order-and-retry` |
| `WhereNull("started_at")`-style claims by workers | `SkipLocked` in a short transaction | `lock-skip-locked-to-claim-work` |
| `schema.Alter` on tables with traffic | `set local lock_timeout` first | `migrate-set-lock-timeout` |
| `.Default(db.Raw(`, `.Change()` of a type, backfills in one migration | No rewrite; batches with `NoTransaction` | `migrate-avoid-table-rewrites` |
| `table.Check(` on existing tables | `not valid`, then `validate` in another migration | `migrate-constraints-not-valid-separately` |
| `DropColumn(`, `RenameColumn(` | The previous deploy already stopped reading the column | `migrate-columns-and-rolling-deploys` |
| `WhereDate(`, `WhereYear(`, `WhereMonth(`, `WhereToday(` on large tables | A `WhereGe`/`WhereLt` range (check local-day boundaries separately) | `query-ranges-not-date-functions` |
| `Paginate(` on feeds and large lists with only previous and next links | `CursorPaginate` and an index on its order (keep `Paginate` for numbered links) | `query-cursor-pagination-for-deep-pages` |
| `.Get(` followed by a loop that adds or counts | `Sum`, `Count`, `GroupBy` in SQL | `query-aggregate-in-the-database` |
| `model.Create` in a loop; `model.Upsert` or `Insert` with large slices | `InsertMany`, or deduplicated batches sized by bound columns | `query-bulk-inserts-in-one-statement` |
| `search:"text"` / `search:"prefix"` on long text; `WhereLike("%..%")`, `WhereContains(` | `search:"fulltext"` and `table.FullText` on the same columns, or a trigram index on the expression the query compares | `query-fulltext-search-not-like` |
| `Count(ctx)` compared with 0 | `Exists` | `query-exists-not-count` |
| `table.Float(` / `table.Double(`, `float64` for money; `map[numeric.Decimal]` | `Decimal` and `numeric.Decimal`, rounded in code; `Equal` or `Cmp`, and the amount's text as a map key | `types-decimal-for-money` |
| `now()`, `current_timestamp`, `UseCurrent()`; `timezone=` in `DATABASE_URL` | Times bound from Go; no zone in the URL | `types-timestamps-stay-utc` |
| `table.String(` / `.Length(` / `Enum(` columns written from forms | `rule.Max` and `rule.In` that match | `types-string-length-matches-validation` |
| `DB_MAX_CONNECTIONS`, `MaxConnections`, `DB_READ_HOSTS`, worker counts | The total per server under `max_connections` minus reserved slots and other clients | `conn-pool-size-per-process` |
| `DB_READ_HOSTS`, `DB_STICKY=false` | `PreventStaleDatabaseReads`; `db.Writer` where needed | `conn-replicas-and-stale-reads` |
| `cfg.Database.Init` | A `statement_timeout`; behind a transaction-mode pooler, set on the role instead | `conn-statement-timeout` |
| `cache.Forget(` inside `db.Transaction`; cached reads by ID | `db.AfterCommit`; the caller authorized the record | `conn-cache-forget-after-commit` |

3. **Report each finding** with the file and line, what happens (the plan node, the lock wait, the error or the wrong value), the rule, and the fix from the rule's Correct example.

## How to Use the Rules

Read individual rule files for the explanation and examples:

```
rules/index-foreign-key-columns.md
rules/lock-check-and-write-in-one-statement.md
rules/migrate-set-lock-timeout.md
```

Each rule file contains:
- Why it matters, with quotes from the docs (and a few source comments) bundled with `go.laravel.com` v0.7.0, and what a test on PostgreSQL 18 measured
- The common version, as a complete Go file that compiles (or a configuration snippet), and what it does
- The version to write

## References

- [Laravel for Go](https://laravel.com/go)
- [Laravel for Go documentation](https://laravel.com/go/docs)
- [laravel/go skeleton](https://github.com/laravel/go)
- [laravel/go-framework](https://github.com/laravel/go-framework)
- [PostgreSQL 18 documentation](https://www.postgresql.org/docs/18/)

## Full Compiled Document

For the complete guide with all rules expanded: `AGENTS.md`
