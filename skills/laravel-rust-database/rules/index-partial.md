---
title: Use a Partial Index for the Small Set of Rows a Hot Query Reads
impact: MEDIUM
impactDescription: Keeps polling and queue-style queries on a tiny index instead of an index over every row
tags: laravel-rust, rust, postgresql, indexes, partial-index, migrations
---

## Use a Partial Index for the Small Set of Rows a Hot Query Reads

**Impact: MEDIUM (Keeps polling and queue-style queries on a tiny index instead of an index over every row)**

## Why It Matters

- **The shape**: a query that always reads the same small subset (unclaimed exports, unpaid invoices, unverified users) and runs often. A partial index holds entries only for the rows matching its `WHERE`, and its column can be the one you sort by
- **The schema builder has no partial index method**: write the statement in the migration. The migrations docs show this exact case: "MySQL and MariaDB have no partial indexes, so they index every row", and branch on `tx.driver()` when the app supports several databases
- **On a table that already holds data, build online**: a plain `CREATE INDEX` blocks writes to the table until it finishes, so build in a migration that takes `&Connection` (`data-indexes-and-migrations` in `laravel-rust-best-practices`). If a run fails partway, it can leave an invalid index; `schema-online-index-retries` shows how to clear it and rerun
- **The query's filter must imply the index's `WHERE`**: here the query filters on `started_at IS NULL`, the index's own condition; the same order and limit without that filter did not use it
- **Repeated runs can switch to a generic plan**: Laravel keeps a bounded cache of named prepared statements on each connection (keyed by the SQL and the kinds of its bound values), reuses one while its entry stays in that cache, and keeps PostgreSQL's default `plan_cache_mode`, "which uses custom plans for the first five runs of a prepared statement and switches to a generic plan when PostgreSQL estimates it is as cheap". The filter here, `started_at IS NULL`, binds no value. For a partial index whose condition the query matches with a bound value: "If a query on a heavily skewed column, a partial index, or a `LIKE` prefix degrades after repeated executions, you may force custom plans per connection" with an `initialize` that runs `SET plan_cache_mode = 'force_custom_plan'` (`ops-statement-timeout`). In a test on a pool of one connection, one builder query run 8 times stayed one prepared statement (`pg_prepared_statements`) and switched to a generic plan after the first runs (5 custom and 3 generic observed); with `force_custom_plan` all 8 runs used custom plans (asserted)
- **Tested on laravel-rust 0.3.0 on PostgreSQL 18** (200,000 claimed exports and 100 unclaimed, after `VACUUM ANALYZE`): the claim query below (`started_at IS NULL`, ordered by `id`, `limit 1`) ran as an `Index Scan` on the partial index (asserted). The partial index was under a fiftieth of the size of the full `started_at` index of the Incorrect migration (asserted; 16 kB against 1,368 kB observed). The same order and limit without the `started_at IS NULL` filter did not use the partial index (asserted; it used `exports_pkey`, observed). Without either index, the claim query removed 200,000 claimed rows by filter before it found one (asserted)

## Incorrect

```rust
use laravel::db::Transaction;

// ❌ Indexes all 200,000 claimed rows to find the few unclaimed ones
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .alter("exports", |table| {
            table.index("started_at");
        })
        .await
}
```

## Correct

```rust
use laravel::db::Connection;

// ✅ Only unclaimed rows, ordered by id; built online
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    connection
        .query("CREATE INDEX CONCURRENTLY exports_unclaimed_index ON exports (id) WHERE started_at IS NULL")
        .statement()
        .await?;

    Ok(())
}
```

```rust
use crate::models::Export;

// The candidate lookup: its filter includes the index's WHERE (claiming it is `lock-skip-locked-claims`)
pub async fn next_unclaimed() -> laravel::Result<Option<Export>> {
    Export::query().filter(Export::started_at.is_null()).order_by(Export::id).first().await
}
```

## Why

- **Small**: it indexes only the rows still to be claimed (16 kB against 1,368 kB, observed in the test)

Reference: `<docs>/migrations.md` (Supporting several databases, Migration structure) · `<docs>/schema.md` (Creating indexes) · `<docs>/database.md` (Connection options and session initialization) · Internal: `lock-skip-locked-claims`, `diag-explain-built-queries`, `ops-statement-timeout`
