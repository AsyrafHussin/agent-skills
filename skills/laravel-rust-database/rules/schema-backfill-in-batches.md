---
title: Backfill Large Tables in Batches From a Migration Without a Transaction
impact: HIGH
impactDescription: Prevents a backfill that locks every row of the table until it finishes, and one that cannot resume after a failure
tags: laravel-rust, rust, postgresql, migrations, backfill, batches, locking
---

## Backfill Large Tables in Batches From a Migration Without a Transaction

**Impact: HIGH (Prevents a backfill that locks every row of the table until it finishes, and one that cannot resume after a failure)**

## Why It Matters

- **One `UPDATE` holds every row**: an `UPDATE` of the whole table inside the migration's transaction locks each row it changes until the migration commits. Any request that updates one of those rows (a user saving a widget) waits for the entire backfill
- **Commit in batches**: "large data backfills often need to commit in batches rather than holding a single long-running transaction. To opt out of the automatic transaction, accept `&AnyConnection` instead of `&mut AnyTransaction<'_>`". "Each statement commits immediately", so a request that updates one row waits for at most the one batch holding that row
- **Make it safe to run again**: "If a non-transactional migration fails partway through, statements that already ran remain applied and the next `migrate` run will execute the file from the top, so write these migrations to be idempotent". The loop below walks every id from the lowest on every run: it reads each batch of ids again and sends an `UPDATE` for each batch, which changes only the selected rows still missing the value (`public_id IS NULL`). A rerun therefore costs a full pass over the ids, with no writes for finished batches; it does not resume from a saved position
- **Stop new gaps first**: rows inserted behind the loop's position while it runs are not revisited. Before the backfill, deploy code in which every insert sets `public_id` and no update clears or replaces one already set. Keep the final check below: it fails the migration (so it is not recorded and runs again) if it finds a `NULL`
- **Read from the writer**: on a connection with read replicas, `select` goes to a replica that may lag; `use_write_connection()` keeps batch discovery on the writer
- **The column comes first**: add it as nullable in an earlier migration (`schema-table-rewrites`)
- **Tested on laravel-rust 0.2.0 on PostgreSQL 18** (`widgets`, 300,000 rows): an update of the first widget, started 300 ms into the Incorrect backfill, waited until the backfill committed (asserted; 0.4 to 1.1 s observed). With the Correct migration the same update waited under 100 ms (asserted; under 2 ms observed). The Correct migration filled every row, and running it a second time left the values unchanged. A row with id `i64::MIN` was filled like any other. A `NULL` row inserted with id `-1` while the migration ran (behind the loop, since the first batch had already started at id 1) made the Correct migration return its error, and the next run filled it

## Incorrect

```rust
use laravel::db::AnyTransaction;

// ❌ One statement in the migration's transaction: every row stays locked until it commits
pub async fn migrate(tx: &mut AnyTransaction<'_>) -> laravel::Result<()> {
    tx.query("UPDATE widgets SET public_id = gen_random_uuid() WHERE public_id IS NULL")
        .update()
        .await?;

    Ok(())
}
```

## Correct

```rust
use laravel::db::{self, AnyConnection};

// ✅ Updates the 1,000 ids it selected (only those still NULL), each batch committed on its own.
// Deploy the code that sets public_id on every insert (and never clears it) before this runs.
pub async fn migrate(connection: &AnyConnection) -> laravel::Result<()> {
    let mut last_id: Option<i64> = None;

    loop {
        let ids = match last_id {
            None => db::query!(connection, "SELECT id FROM widgets ORDER BY id LIMIT 1000"),
            Some(last_id) => db::query!(connection, "SELECT id FROM widgets WHERE id > {last_id} ORDER BY id LIMIT 1000"),
        }
        .use_write_connection()
        .select_as::<i64>()
        .await?;

        let Some(&max_id) = ids.last() else {
            break;
        };

        db::query!(
            connection,
            "UPDATE widgets SET public_id = gen_random_uuid() WHERE id IN ({...ids}) AND public_id IS NULL"
        )
        .update()
        .await?;

        last_id = Some(max_id);
    }

    let missing = db::query!(connection, "SELECT count(*) FROM widgets WHERE public_id IS NULL")
        .use_write_connection()
        .scalar::<i64>()
        .await?
        .unwrap_or(0);

    if missing > 0 {
        return Err(laravel::Error::msg(format!("{missing} widgets still have no public_id; run migrate again")));
    }

    Ok(())
}
```

## Why

- **Requests keep working during the backfill**: each lock lasts one batch
- **A failure leaves finished batches in place**, and the next `migrate` reads all ids again and fills what is left
- **The migration is recorded only if its final count found no `NULL`**

Reference: `<docs>/migrations.md` (Running a migration without a transaction, Running migrations) · `<docs>/database.md` (Read and write connections) · Internal: `schema-table-rewrites`, `schema-deploy-order-for-columns`
