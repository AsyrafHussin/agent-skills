---
title: Run Independent Queries and Calls Concurrently With laravel::task
impact: HIGH
impactDescription: Cuts handler latency from the sum of its calls to the slowest one, without losing the application context
tags: laravel-rust, rust, async, concurrency, try-join, task, tokio
---

## Run Independent Queries and Calls Concurrently With laravel::task

**Impact: HIGH (Cuts handler latency from the sum of its calls to the slowest one, without losing the application context)**

## Why It Matters

- **The practice**: when a handler needs several independent results, run them together with `task::try_join!` (stops at the first error) or `task::join!`. "Pass the futures without `.await`, since the macro awaits them for you." For a list of items, `task::map(items, limit, ..)` caps how many run at once and "returns the results in the order of the input items"
- **Sequential awaits**: `a.await?; b.await?;` works, but takes the sum of both latencies
- **Not `tokio::spawn`**: "Prefer these helpers over `tokio::spawn`: they propagate the application's context and tracing span." Code in a raw `tokio::spawn` that touches `laravel::config()`, the container or the cache panics: `` `laravel::config()` can only be used inside the application ``
- **Not inside a transaction**: a transaction holds one connection, so joined queries inside it still take turns (in the crate source, the connection sits behind a lock), and "A query from a task started with `task::spawn` fails, because the task could outlive the transaction"
- **`map` limit**: a limit of `0` panics

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::{Post, User};

// ❌ Three independent queries, one after the other
pub async fn dashboard() -> laravel::Result<Json<(u64, u64, u64)>> {
    let users = User::query().count().await?;
    let posts = Post::query().count().await?;
    let drafts = Post::query().filter(Post::published_at.is_null()).count().await?;

    Ok(Json((users, posts, drafts)))
}
```

## Correct

```rust
use laravel::prelude::*;
use laravel::task;

use crate::models::{Post, User};

// ✅ The three queries run concurrently; the handler waits for the slowest
pub async fn dashboard() -> laravel::Result<Json<(u64, u64, u64)>> {
    let (users, posts, drafts) = task::try_join!(
        User::query().count(),
        Post::query().count(),
        Post::query().filter(Post::published_at.is_null()).count(),
    )?;

    Ok(Json((users, posts, drafts)))
}

// ✅ Many independent API calls, at most 5 at a time, results in input order
// (for many rows from your own database, one query with is_in is better than many)
pub async fn prices(skus: Vec<String>) -> laravel::Result<Vec<serde_json::Value>> {
    let prices = task::map(skus, 5, async |sku| {
        laravel::http::client::get("https://api.example.com/prices/{sku}")
            .url_parameters([("sku", sku)])
            .timeout(2.seconds())
            .ensure_successful()
            .await?
            .json::<serde_json::Value>()
    })
    .await?;

    Ok(prices)
}
```

## Why

- **Faster pages** for free when the work is independent
- **Context kept**: logs, tracing, config and the container work inside the concurrent tasks

Reference: `<docs>/tasks.md` (Running operations concurrently, Limiting concurrency) · `<docs>/context.md` · `<docs>/database.md` (Transactions) · Internal: `run-blocking-work`, `run-background-vs-queue`
