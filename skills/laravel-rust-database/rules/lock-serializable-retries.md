---
title: Use SERIALIZABLE With transaction_with_attempts When a Rule Spans Several Rows
impact: HIGH
impactDescription: Prevents limits such as at most three drafts per user, or one booking per slot, being broken by concurrent requests
tags: laravel-rust, rust, postgresql, serializable, isolation, retries, transactions
---

## Use SERIALIZABLE With transaction_with_attempts When a Rule Spans Several Rows

**Impact: HIGH (Prevents limits such as at most three drafts per user, or one booking per slot, being broken by concurrent requests)**

## Why It Matters

- **Count, then insert is a race**: two requests both count two drafts, both insert, and the user has four. There is no single row to lock with `lock_for_update` (the rows that matter are the ones being inserted), and a unique index cannot express a limit of three
- **SERIALIZABLE makes PostgreSQL detect it**: run `SET TRANSACTION ISOLATION LEVEL SERIALIZABLE` as the first statement inside the transaction. When two serializable transactions read and write in a way no one-at-a-time order could produce, PostgreSQL aborts one with a serialization failure (SQLSTATE `40001`)
- **Retry the aborted one**: `db::transaction_with_attempts` runs the closure again on a deadlock and, on PostgreSQL, on a serialization failure (SQLSTATE `40001` and `40P01`; `is_retryable` in the `laravel-rust-database` crate's `db/driver/error.rs` retries exactly these two on PostgreSQL, and the test below showed the retry). The retry sees the other request's committed row and refuses. "Each attempt runs a fresh copy of the closure, so the closure must be `Clone`"
- **Laravel has no isolation-level setting**: the `SET TRANSACTION` statement must come before any other query in the transaction, so make it the closure's first line, and call the function outside any other transaction: inside one, `transaction_with_attempts` runs the closure once in a savepoint (`lock-order-and-deadlocks`), where `SET TRANSACTION` fails (`must not be called in a subtransaction` in the test) and nothing is retried. Since 0.4.0, "To check whether a transaction is open on the default connection, call `db::in_transaction()`"; the Correct function uses it to refuse that case before it queries
- **Every path must follow the same protocol**: the database detects conflicts only among serializable transactions. Every write that can change a user's draft count is part of the protocol: creating a draft, moving a post into or out of `draft`, and moving a post to another owner. Each must run as a serializable transaction (`SET TRANSACTION ISOLATION LEVEL SERIALIZABLE` first, inside `transaction_with_attempts`) that re-counts the affected users' drafts before it writes; one that runs in a plain transaction bypasses the check. When all attempts fail, `transaction_with_attempts` returns the last error; report that the request could not be completed and let the caller retry, never treat it as success
- **The simpler alternative** when the rule belongs to one parent row: lock that row first (`User::query().lock_for_update().find_or_fail(user_id)`), so requests for the same user run one at a time (`lock-read-modify-write`). It works only if every path that adds or moves a draft locks the same user row (both users' rows, in id order, for a move) and re-counts before writing
- **Tested on laravel-rust 0.4.0 on PostgreSQL 18**: a user had two drafts and two requests created a draft at the same time (a third transaction held inserts back for 300 ms so both counted first). The Incorrect function returned `true` twice and left four drafts. The Correct function returned `true` once and `false` once and left three. The same race with a single attempt (no retry) failed with `could not serialize access due to read/write dependencies among transactions`. `SET TRANSACTION` after another query in the same transaction failed with `SET TRANSACTION ISOLATION LEVEL must be called before any query`. Called inside `db::transaction`, the Correct function returned its error and created no draft

## Incorrect

```rust
use laravel::db;
use laravel::model::create;

use crate::models::Post;

// ❌ Both requests count 2 drafts and both insert: the limit of 3 is broken
pub async fn create_draft(user_id: u64, title: &str) -> laravel::Result<bool> {
    db::transaction(async |_| {
        let drafts = Post::query().filter(Post::user_id.eq(user_id) & Post::status.eq("draft")).count().await?;

        if drafts >= 3 {
            return Ok(false);
        }

        create!(Post { user_id: user_id, title: title, body: "", status: "draft" }).await?;

        Ok(true)
    })
    .await
}
```

## Correct

```rust
use laravel::db;
use laravel::model::create;

use crate::models::Post;

// ✅ PostgreSQL aborts one of two conflicting transactions; the retry sees the other's draft
pub async fn create_draft(user_id: u64, title: &str) -> laravel::Result<bool> {
    // Inside another transaction the closure would run once, in a savepoint, where SET TRANSACTION fails
    if db::in_transaction()? {
        return Err(laravel::Error::msg("create_draft must run outside a transaction"));
    }

    db::transaction_with_attempts(5, async |_| {
        db::query!("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE").statement().await?;

        let drafts = Post::query().filter(Post::user_id.eq(user_id) & Post::status.eq("draft")).count().await?;

        if drafts >= 3 {
            return Ok(false);
        }

        create!(Post { user_id: user_id, title: title, body: "", status: "draft" }).await?;

        Ok(true)
    })
    .await
}
```

## Why

- **The limit holds between callers that use this function**, without a lock you would have to find a row for
- **Retries are automatic and bounded**; keep side effects that cannot run twice out of the closure (`db::after_commit` or a queued job)

Reference: `<docs>/database.md` (Handling deadlocks, After-commit work) · Internal: `lock-read-modify-write`, `lock-order-and-deadlocks`
