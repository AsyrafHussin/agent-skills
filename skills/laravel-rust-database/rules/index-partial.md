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
- **On a table that already holds data, build online**: a plain `CREATE INDEX` blocks writes to the table until it finishes, so build in a migration that takes `&AnyConnection` (`data-indexes-and-migrations` in `laravel-rust-best-practices`). If a run fails partway, it can leave an invalid index; `schema-online-index-retries` shows how to clear it and rerun
- **The query's filter must imply the index's `WHERE`**: here the query filters on `started_at IS NULL`, the index's own condition; the same order and limit without that filter did not use it
- **Tested on laravel-rust 0.2.0 on PostgreSQL 18** (200,000 claimed exports and 100 unclaimed, after `VACUUM ANALYZE`): the claim query below (`started_at IS NULL`, ordered by `id`, `limit 1`) ran as an `Index Scan` on the partial index (asserted). The partial index was under a fiftieth of the size of the full `started_at` index of the Incorrect migration (asserted; 16 kB against 1,368 kB observed). The same order and limit without the `started_at IS NULL` filter did not use the partial index (asserted; it used `exports_pkey`, observed). Without either index, the claim query removed 200,000 claimed rows by filter before it found one (asserted)

## Incorrect

```rust
use laravel::db::AnyTransaction;

// ❌ Indexes all 200,000 claimed rows to find the few unclaimed ones
pub async fn migrate(tx: &mut AnyTransaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .alter("exports", |table| {
            table.index("started_at");
        })
        .await
}
```

## Correct

```rust
use laravel::db::AnyConnection;

// ✅ Only unclaimed rows, ordered by id; built online
pub async fn migrate(connection: &AnyConnection) -> laravel::Result<()> {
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

Reference: `<docs>/migrations.md` (Supporting several databases, Migration structure) · `<docs>/schema.md` (Creating indexes) · Internal: `lock-skip-locked-claims`, `diag-explain-built-queries`
