---
title: Clear the Invalid Index a Failed Online Build Leaves Behind
impact: MEDIUM
impactDescription: Prevents a failed concurrent index build from blocking every later deploy
tags: laravel-rust, rust, postgresql, migrations, create-index-concurrently, online, retries
---

## Clear the Invalid Index a Failed Online Build Leaves Behind

**Impact: MEDIUM (Prevents a failed concurrent index build from blocking every later deploy)**

## Why It Matters

- **Online builds run outside a transaction**: `.online()` and `CREATE INDEX CONCURRENTLY` need a migration that takes `&AnyConnection` (this rule builds on `data-indexes-and-migrations` in `laravel-rust-best-practices`). Without the migration's transaction, a failure is not rolled back: "statements that already ran remain applied and the next `migrate` run will execute the file from the top"
- **A failed build can leave an index behind**: "A failed concurrent build leaves an invalid index behind, so drop it before trying again." In the test, the rerun then failed on that leftover. A build that fails before it starts (a typo, an unknown operator class) leaves nothing; fix the cause first
- **The recipe, for a standalone index**: before building, look the index up in `pg_index` by name and table. If it is invalid, drop it with `DROP INDEX CONCURRENTLY`, then build. The check does not compare definitions, so it would also drop a different invalid index with that name on that table. If a valid one exists (built by an earlier run, including one that stopped before the migration was recorded, or by something else), the build fails with `already exists`; inspect it by hand. The builder's `unique(..).online()` also attaches a constraint in a second statement, which this recipe does not cover
- **Statement timeouts apply to the build**: the concurrent build uses the connection's `statement_timeout`. "Migrations run against your default connection unless you pass `--database`", so a limit set with `initialize` on the default connection (`ops-statement-timeout`) applies to the build too and can cancel it partway
- **Unique builds fail on existing duplicates**: clean them up in an earlier migration
- **One runner at a time**: "When deploying across multiple servers, run `migrate` from a single server or deployment step"
- **Tested on laravel-rust 0.2.0 on PostgreSQL 18** (asserted; `widgets` with two rows named the same): the Incorrect migration failed (observed error `could not create unique index "widgets_name_unique"`) and left `widgets_name_unique` with `indisvalid = false`; after the duplicate was removed, running it again failed (observed: `relation "widgets_name_unique" already exists`). From that state the Correct migration dropped the invalid index and built a valid one; running it again then failed with `already exists` (observed) and left that index in place

## Incorrect

```rust
use laravel::db::AnyConnection;

// ❌ If a failed build leaves an invalid index, every rerun fails on it
pub async fn migrate(connection: &AnyConnection) -> laravel::Result<()> {
    connection
        .query("CREATE UNIQUE INDEX CONCURRENTLY widgets_name_unique ON public.widgets (name)")
        .statement()
        .await?;

    Ok(())
}
```

## Correct

```rust
use laravel::db::{self, AnyConnection};

// ✅ Drops an invalid leftover from a failed run on this table, then builds online
pub async fn migrate(connection: &AnyConnection) -> laravel::Result<()> {
    let invalid = db::query!(
        connection,
        "SELECT NOT indisvalid FROM pg_index
         WHERE indexrelid = to_regclass('public.widgets_name_unique') AND indrelid = 'public.widgets'::regclass"
    )
    .use_write_connection()
    .scalar::<bool>()
    .await?;

    if invalid == Some(true) {
        connection.query("DROP INDEX CONCURRENTLY public.widgets_name_unique").statement().await?;
    }

    connection
        .query("CREATE UNIQUE INDEX CONCURRENTLY widgets_name_unique ON public.widgets (name)")
        .statement()
        .await?;

    Ok(())
}
```

## Why

- **An invalid leftover from a failed build is cleared** on the next run, once the cause (duplicates, a timeout) is fixed

Reference: `<docs>/migrations.md` (Running a migration without a transaction, Choosing a connection, Running migrations in production) · `<docs>/schema.md` (Changing large tables, Introduction) · Internal: `ops-statement-timeout`, `laravel-rust-best-practices`
