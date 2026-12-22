---
title: Bound How Long a Request Waits for a Lock, and Hold Locks Briefly
impact: HIGH
impactDescription: Prevents requests piling up behind one slow transaction until the pool and the server run out of workers
tags: laravel-rust, rust, postgresql, locking, no-wait, lock-timeout, transactions
---

## Bound How Long a Request Waits for a Lock, and Hold Locks Briefly

**Impact: HIGH (Prevents requests piling up behind one slow transaction until the pool and the server run out of workers)**

## Why It Matters

- **Row locks wait without limit by default**: "By default, a locking query waits until conflicting locks are released." If the holder is a slow job, or a transaction that makes an HTTP call, every request for that row waits as long, each one holding a pooled connection (`ops-pool-size`)
- **Fail fast**: `no_wait()` makes the query "fail immediately when a row is locked". It covers row locks only: a conflicting table lock still makes the query wait (bound that with `lock_timeout`). Turn that error into an answer that the row is busy, instead of a `500`. PostgreSQL reports it with SQLSTATE `55P03`; Laravel has no helper for it (the helpers are `is_unique_violation`, `is_foreign_key_violation`, `is_check_violation` and `is_lost_connection`), so check the code on `db::DatabaseError` with `as_server_error()`
- **Or wait a little**: `SET LOCAL lock_timeout` as the first statement of a `db::transaction` limits every lock wait in that transaction and ends with the transaction; call such code outside any other transaction. It fails with the same `55P03`
- **Keep the holder short**: lock, write and commit; send mail, call APIs and render after the commit (`db::after_commit`, or a queued job). A transaction stays open, and its locks held, for as long as its closure runs
- **Tested on laravel-rust 0.5.0 on PostgreSQL 18**: while another transaction held the export row for 1.5 s, the Incorrect function waited about 1.4 s; `start_export_now` returned `None` after a few milliseconds (under 200 ms asserted; 1 to 6 ms in most runs and 102 ms in one, observed) with the error `could not obtain lock on row in relation "exports"`, and `start_export_within` returned `None` after 200 to 600 ms (the 200 ms timeout plus the round trips; 0.28 to 0.43 s observed) with `canceling statement due to lock timeout`. Afterwards, `SHOW lock_timeout` on five pooled connections returned `0` on each, so the `SET LOCAL` had ended with its transaction. With no other holder, `start_export_now` started the export, and a second call for the same export returned `None` instead of overwriting `started_at` and `worker`; `start_export_within` did the same on a fresh export

## Incorrect

```rust
use laravel::db;
use laravel::model::update;

use crate::models::Export;

// ❌ Waits for as long as any other transaction holds the row
pub async fn start_export(export_id: i64, worker: &str) -> laravel::Result<Export> {
    db::transaction(async |_| {
        let mut export = Export::query().lock_for_update().find_or_fail(export_id).await?;

        update!(export { started_at: laravel::now(), worker: worker }).await?;

        Ok(export)
    })
    .await
}
```

## Correct

```rust
use laravel::db;
use laravel::model::update;

use crate::models::Export;

/// PostgreSQL's SQLSTATE for "lock not available", from `no_wait` and `lock_timeout`.
fn is_lock_not_available(error: &laravel::Error) -> bool {
    error
        .downcast_ref::<db::DatabaseError>()
        .and_then(|error| error.as_server_error())
        .is_some_and(|server| server.code.as_deref() == Some("55P03"))
}

// ✅ Fails at once when the row is locked. None: busy, already started, or no such export
pub async fn start_export_now(export_id: i64, worker: &str) -> laravel::Result<Option<Export>> {
    let result = db::transaction(async |_| {
        let Some(mut export) = Export::query()
            .filter(Export::id.eq(export_id) & Export::started_at.is_null())
            .lock_for_update()
            .no_wait()
            .first()
            .await?
        else {
            return Ok(None);
        };

        update!(export { started_at: laravel::now(), worker: worker }).await?;

        Ok(Some(export))
    })
    .await;

    match result {
        Ok(export) => Ok(export),
        Err(error) if is_lock_not_available(&error) => Ok(None),
        Err(error) => Err(error),
    }
}

// ✅ Waits at most 200 ms for any lock in this transaction. Call it outside any other
// transaction
pub async fn start_export_within(export_id: i64, worker: &str) -> laravel::Result<Option<Export>> {
    let result = db::transaction(async |_| {
        db::query!("SET LOCAL lock_timeout = '200ms'").statement().await?;

        let Some(mut export) = Export::query()
            .filter(Export::id.eq(export_id) & Export::started_at.is_null())
            .lock_for_update()
            .first()
            .await?
        else {
            return Ok(None);
        };

        update!(export { started_at: laravel::now(), worker: worker }).await?;

        Ok(Some(export))
    })
    .await;

    match result {
        Ok(export) => Ok(export),
        Err(error) if is_lock_not_available(&error) => Ok(None),
        Err(error) => Err(error),
    }
}
```

## Why

- **One slow holder no longer stalls every request** for the same row: with `no_wait` the request does not wait for the row lock, and `lock_timeout` caps each lock wait in the transaction (other work in the transaction, and a table lock under `no_wait`, can still keep the connection longer)
- **The caller decides**: answer that the export is busy, or retry later from a job

Reference: `<docs>/queries.md` (Pessimistic locking) · `<docs>/database.md` (Handling errors, After-commit work) · Internal: `lock-read-modify-write`, `ops-pool-size`, `schema-lock-timeout-in-migrations`
