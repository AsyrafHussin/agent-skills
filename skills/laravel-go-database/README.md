# Laravel for Go Database

Database performance and safety for apps built with [Laravel for Go](https://laravel.com/go) (`go.laravel.com` 0.2.x) on PostgreSQL: indexes, locking and concurrency, schema changes on live tables, queries, column types, connections, caching and diagnosing slow queries. 29 rules across 7 categories.

**Version:** 1.0.0 (December 2026)

**Targets:** `go.laravel.com` 0.2.x on Go 1.27+ and PostgreSQL 18; every Go example compiles against v0.2.0, and every tested claim has a named test on PostgreSQL 18.7

## Overview

Each of these was measured on go.laravel.com v0.2.0 and PostgreSQL 18:

- `ForeignID("post_id").Constrained()` adds no index, so a post's comments, and the cascade when a post is deleted, scan the whole table
- `model.Unique` lets two concurrent sign-ups with the same email both insert; only a unique index stops it
- A plain index build in a migration blocks inserts until the migration commits, and `Online()` in a `NoTransaction` migration makes `migrate` hang on v0.2.0, waiting on `migrate`'s own lock transaction
- `WhereJSONContains` writes `coalesce(.. @> $1, false)`, which skips the GIN index
- Reading stock, checking it and writing it in a transaction sells the last item twice
- A migration adding a column, waiting for its lock behind one open transaction, made a later `select` on the table wait too; `lock_timeout` makes it give up after a set wait
- Adding or dropping a column makes each cached `select "posts".*` fail once per connection with `cached plan must not change result type` (a query naming its columns failed once when a selected column's type changed, and on every run once a selected column was dropped)
- `WhereDate` and `WhereYear` read every row in the test; page 10,000 with `Paginate` read 150,000 rows to return 15
- `model.Upsert` sends all its rows in one statement and fails past 65,535 parameters
- `search:"text"` searched with `ilike '%..%'` as a `Seq Scan`; `search:"fulltext"` with `table.FullText` used the GIN index
- A `timezone` in `DATABASE_URL` shifted comparisons with `now()`, and `UseCurrent()` defaults, by 8 hours on a `timestamp` column
- `cache.Forget` inside a transaction lets another request cache the old value again before the commit

A new app ships a `database-and-models` skill in `.agents/skills/` that describes how the database layer works; this skill complements it. It builds on `laravel-go-best-practices` (N+1 queries, transactions and `LockForUpdate`, side effects after the commit, writes that skip hooks, chunking) and `laravel-go-audit` (SQL injection), links to their rules, and adds the PostgreSQL behaviour, measurements and limits where it touches the same topics.

## Categories

### 1. Indexes (Critical)
Foreign key indexes, unique indexes under concurrency, index builds on live tables, composite column order, expression indexes, JSONB containment with GIN, partial indexes.

### 2. Locking and Concurrency (Critical)
Check and write in one statement, lock order and retries, `SkipLocked` work claims.

### 3. Schema Changes (Critical)
Lock timeouts, changes without table rewrites and batched backfills, `NOT VALID` constraints, columns and rolling deploys.

### 4. Queries (High)
Date ranges, cursor pagination, aggregates in the database, bulk inserts and upserts, full-text search, `Exists` instead of `Count`.

### 5. Column Types (High)
Decimal money, timestamps and the session time zone, lengths and enum values that match validation.

### 6. Connections and Caching (High)
Pool sizes across processes, statement timeouts, read replicas and stale reads, cache invalidation after the commit.

### 7. Diagnosing (Medium)
`EXPLAIN (ANALYZE, BUFFERS)` of the SQL the code builds, slow-query logging.

## Rules

| Rule | Category | Impact |
|------|----------|--------|
| `index-foreign-key-columns` | Indexes | CRITICAL |
| `index-unique-under-concurrency` | Indexes | CRITICAL |
| `index-online-without-transaction` | Indexes | CRITICAL |
| `index-composite-column-order` | Indexes | HIGH |
| `index-expression-indexes` | Indexes | HIGH |
| `index-jsonb-containment` | Indexes | HIGH |
| `index-partial-indexes` | Indexes | MEDIUM |
| `lock-check-and-write-in-one-statement` | Locking and Concurrency | CRITICAL |
| `lock-same-order-and-retry` | Locking and Concurrency | HIGH |
| `lock-skip-locked-to-claim-work` | Locking and Concurrency | HIGH |
| `migrate-set-lock-timeout` | Schema Changes | CRITICAL |
| `migrate-avoid-table-rewrites` | Schema Changes | CRITICAL |
| `migrate-constraints-not-valid-separately` | Schema Changes | HIGH |
| `migrate-columns-and-rolling-deploys` | Schema Changes | HIGH |
| `query-ranges-not-date-functions` | Queries | HIGH |
| `query-cursor-pagination-for-deep-pages` | Queries | HIGH |
| `query-aggregate-in-the-database` | Queries | HIGH |
| `query-bulk-inserts-in-one-statement` | Queries | HIGH |
| `query-fulltext-search-not-like` | Queries | HIGH |
| `query-exists-not-count` | Queries | MEDIUM |
| `types-decimal-for-money` | Column Types | HIGH |
| `types-timestamps-stay-utc` | Column Types | HIGH |
| `types-string-length-matches-validation` | Column Types | MEDIUM |
| `conn-pool-size-per-process` | Connections and Caching | HIGH |
| `conn-replicas-and-stale-reads` | Connections and Caching | HIGH |
| `conn-statement-timeout` | Connections and Caching | MEDIUM |
| `conn-cache-forget-after-commit` | Connections and Caching | MEDIUM |
| `diag-explain-the-built-query` | Diagnosing | HIGH |
| `diag-log-slow-queries` | Diagnosing | MEDIUM |

## Usage

```
Why is this Laravel for Go query slow on PostgreSQL?
Write a migration that adds an index to a busy posts table in Laravel for Go
Review these Laravel for Go migrations before we deploy
```

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-go-database
```

## License

MIT
