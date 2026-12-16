---
title: Move Blocking and CPU-Heavy Work to spawn_blocking
impact: HIGH
impactDescription: Stops one slow request or job from stalling every other request on the same thread, and blocking code that ignores job timeouts
tags: laravel-rust, rust, async, blocking, spawn-blocking, tokio, performance
---

## Move Blocking and CPU-Heavy Work to spawn_blocking

**Impact: HIGH (Stops one slow request or job from stalling every other request on the same thread, and blocking code that ignores job timeouts)**

## Why It Matters

- **What blocks**: "CPU-intensive work or synchronous libraries (like image resizing or building a large export) block their OS thread until finished, delaying other requests sharing that thread." So do `std::thread::sleep`, `std::fs` and blocking clients inside async code
- **The fix**: `task::spawn_blocking(move || ..)` "runs the closure on a dedicated blocking thread pool while preserving your application context". Wait with `task::sleep(..)`, never `std::thread::sleep`
- **Not needed for I/O**: "Database queries and HTTP client requests are already async and do not need `spawn_blocking`"
- **Jobs**: a timeout cancels a job "at its next `.await` point", so blocking code on the async thread keeps running past its timeout and holds the worker's thread. In `spawn_blocking` the timeout fires on time and frees the worker, but the closure keeps running (next point), so a retry can overlap it: bound the work itself (a row limit, or a deadline the closure checks) and keep its side effects safe to repeat
- **It cannot be cancelled**: "Once a blocking closure starts running, it cannot be cancelled mid-flight; wrapping its handle in `task::timeout` stops waiting ... but the closure itself still runs to completion", and server shutdown does not wait for it

## Incorrect

```rust
use crate::models::Post;

fn build_csv(titles: &[String]) -> String {
    titles.iter().map(|t| format!("\"{}\"\n", t.replace('"', "\"\""))).collect()
}

// ❌ Building a large export on the async thread: every request on this thread waits
pub async fn export() -> laravel::Result<String> {
    let titles = Post::query().filter(Post::published_at.is_not_null()).order_by(Post::id.asc()).pluck(Post::title).await?;

    Ok(build_csv(&titles))
}
```

## Correct

```rust
use laravel::task;

use crate::models::Post;

fn build_csv(titles: &[String]) -> String {
    titles.iter().map(|t| format!("\"{}\"\n", t.replace('"', "\"\""))).collect()
}

// ✅ The query is async and bounded; the CPU work runs on the blocking pool
pub async fn export() -> laravel::Result<String> {
    let titles = Post::query()
        .filter(Post::published_at.is_not_null())
        .order_by(Post::id.asc())
        .limit(10_000)
        .pluck(Post::title)
        .await?;

    let csv = task::spawn_blocking(move || build_csv(&titles)).await?;

    Ok(csv)
}
```

For complete exports, dispatch a job that reads the rows with `chunk_by_id` and writes the file to storage as it goes, instead of building it in the request.

## Why

- **One slow request stays one slow request**
- **Job timeouts fire on time** when blocking work is off the async thread; the work itself stays bounded by its own limit

Reference: `<docs>/tasks.md` (Blocking work, Time limits and pauses) · `<docs>/queues.md` (Retries and timeouts) · Internal: `run-concurrent-work`, `jobs-payloads-retries-idempotency`
