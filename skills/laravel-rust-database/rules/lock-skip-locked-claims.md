---
title: Claim Work Rows With skip_locked Inside the Transaction That Marks Them
impact: CRITICAL
impactDescription: Prevents two workers processing the same row, which sends duplicate exports, emails or charges
tags: laravel-rust, rust, postgresql, skip-locked, locking, workers, queues
---

## Claim Work Rows With skip_locked Inside the Transaction That Marks Them

**Impact: CRITICAL (Prevents two workers processing the same row, which sends duplicate exports, emails or charges)**

## Why It Matters

- **The pattern**: "Call `skip_locked()` to omit rows locked by other transactions, which is useful when multiple workers claim jobs from a shared table". Each worker locks the next free row, marks it as taken, and commits; the others skip the locked row instead of waiting for it
- **The lock lasts as long as the transaction**: row locks are held "until your transaction ends". Outside `db::transaction`, the `SELECT ... FOR UPDATE SKIP LOCKED` is its own transaction, so the lock is gone by the time your code runs the `update!`, and a second worker can select the same row. The queries docs' own `skip_locked` snippet runs a bare query; put it in a transaction with the write that claims the row
- **What `skip_locked` adds**: on a query without a lock, it adds `for update skip locked` (the doc comment on `skip_locked` in the `laravel-rust-database` crate says so, and `to_sql()` showed `for update skip locked`)
- **Filter and order on an index**: the claim query runs on every poll; index the filter, such as a partial index on unclaimed rows (`index-partial`)
- **Queue jobs instead when you can**: for background work in general, dispatch queued jobs (`run-background-vs-queue` in `laravel-rust-best-practices`). On PostgreSQL, the `database` queue driver (0.4.0 and 0.5.0) claims each job in a single `UPDATE` whose filter picks the next job's id with `skip_locked` (in the `laravel-rust-queue` crate's `queue/database.rs`), so queued jobs need none of this code. Use this pattern for rows that are your own domain data, such as exports or payouts
- **Tested on laravel-rust 0.5.0 on PostgreSQL 18**: two workers running the Incorrect claim at the same moment claimed the same export in most rounds (observed, timing dependent: 16 to 18 of 20 rounds in six runs). When a third transaction held writes to the table back for 300 ms (`LOCK TABLE ... IN SHARE MODE`, which lets `FOR UPDATE` reads through), as a slow server can, and the second worker polled once the first one's update was waiting, both workers claimed the same export in 20 of 20 rounds (asserted). Under the same hold, the Correct claim gave the two workers different exports in all 20 rounds (asserted). `to_sql()` of a query with `skip_locked()` showed `for update skip locked`

## Incorrect

```rust
use laravel::model::update;

use crate::models::Export;

// ❌ The SELECT ... FOR UPDATE SKIP LOCKED commits on its own, so its lock is released before
// the update; another worker can claim the same export in between
pub async fn claim_next(worker: &str) -> laravel::Result<Option<Export>> {
    let Some(mut export) = Export::query()
        .filter(Export::started_at.is_null())
        .order_by(Export::id)
        .skip_locked()
        .first()
        .await?
    else {
        return Ok(None);
    };

    update!(export { started_at: laravel::now(), worker: worker }).await?;

    Ok(Some(export))
}
```

## Correct

```rust
use laravel::db;
use laravel::model::update;

use crate::models::Export;

// ✅ The lock is held until the claim commits; other workers skip this row and take the next
pub async fn claim_next(worker: &str) -> laravel::Result<Option<Export>> {
    db::transaction(async |_| {
        let Some(mut export) = Export::query()
            .filter(Export::started_at.is_null())
            .order_by(Export::id)
            .skip_locked()
            .first()
            .await?
        else {
            return Ok(None);
        };

        update!(export { started_at: laravel::now(), worker: worker }).await?;

        Ok(Some(export))
    })
    .await
}
```

## Why

- **Each row is claimed once**: the lock and the mark that claims the row commit together
- **Workers do not queue behind each other's claimed rows**: a row another worker has locked is skipped. `skip_locked` applies to row locks only; a table-level lock (a migration's `ALTER TABLE`, for example) still makes the query wait
- **Do the slow work after the claim commits**, not inside the claiming transaction, so the lock is short (`lock-bounded-waits`)

Reference: `<docs>/queries.md` (Pessimistic locking) · `<docs>/database.md` (Transactions) · Internal: `index-partial`, `lock-bounded-waits`
