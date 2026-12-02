---
title: Wrap Related Writes in a Transaction, and Know What Waits for the Commit
impact: CRITICAL
impactDescription: Prevents half-written data, and emails or calls that go out for changes that were rolled back
tags: laravel-rust, rust, transactions, after-commit, jobs, events, mail
---

## Wrap Related Writes in a Transaction, and Know What Waits for the Commit

**Impact: CRITICAL (Prevents half-written data, and emails or calls that go out for changes that were rolled back)**

## Why It Matters

- **The practice**: writes that must succeed together go in `db::transaction`; "Laravel commits automatically when the closure returns `Ok` and rolls back on error". Every query on the transaction's connection joins it, "even queries that don't go through `tx`"
- **Deferred until commit, dropped on rollback**: jobs ("discards it if the transaction rolls back"), events and model-event listeners, queued mail and notifications, broadcasts, workflow starts and search syncs
- **Not deferred**:
  - `mail::to(..).send(..)`, which sends at once
  - `dispatch_sync`, which "executes immediately even inside an open database transaction"
  - `#[listener(at_dispatch)]` listeners
  - HTTP calls and anything outside the database
  - a query from `task::spawn`, which fails ("the task could outlive the transaction")
- **After the commit**: use `db::after_commit(..)` for in-process follow-ups. If a deferred step fails after the commit, the data stays committed and you get an `AfterCommitError`: "Avoid retrying the transaction", or the order is created twice
- **Tested on laravel-rust 0.1.4** (with `queue::fake()`): a job dispatched inside a transaction was not pushed while the transaction was open, and was never pushed when the transaction then failed with the closure's own error; after a commit it was pushed

## Incorrect

```rust
use laravel::model::{create, update};

use crate::models::{Post, User};

// ❌ Two writes without a transaction: if the second fails, the post exists without the counter change
pub async fn publish_first_post(user: &User, title: &str) -> laravel::Result<Post> {
    let mut post = create!(Post { user: user, title: title, body: "" }).await?;

    update!(post { published_at: laravel::now(), views += 1 }).await?;

    Ok(post)
}
```

## Correct

```rust
use laravel::db;
use laravel::model::{create, update};
use laravel::queue::{Queueable, job};

use crate::models::{Post, User};

#[derive(Queueable)]
pub struct NotifyFollowers {
    pub post_id: i64,
}

#[job(name = "posts.notify-followers", tries = 3)]
impl NotifyFollowers {
    async fn handle(self) -> laravel::Result<()> {
        Ok(())
    }
}

// ✅ Both writes commit together; the job is pushed only after the commit, and dropped on rollback
pub async fn publish_first_post(user: &User, title: &str) -> laravel::Result<Post> {
    db::transaction(async |_tx| {
        let mut post = create!(Post { user: user, title: title, body: "" }).await?;

        update!(post { published_at: laravel::now(), views += 1 }).await?;

        NotifyFollowers { post_id: post.id }.dispatch().await?;

        Ok(post)
    })
    .await
}
```

## Why

- **All or nothing** for data that belongs together
- **No messages about changes that never happened**: queued work follows the commit, so roll back and it is as if nothing was sent

Reference: `<docs>/database.md` (Transactions, After-commit work) · `<docs>/queues.md` (Database transactions) · `<docs>/events.md` (Database transactions) · `<docs>/mail.md` (Queueing mail) · Internal: `jobs-payloads-retries-idempotency`, `run-background-vs-queue`
