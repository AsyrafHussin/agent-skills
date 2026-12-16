---
title: Cache With remember, Lock With get, and Share the Store Across Processes
impact: MEDIUM
impactDescription: Prevents stampedes on cache misses, locks held until they expire, and locks that coordinate nothing across servers
tags: laravel-rust, rust, cache, locks, remember, flexible, concurrency
---

## Cache With remember, Lock With get, and Share the Store Across Processes

**Impact: MEDIUM (Prevents stampedes on cache misses, locks held until they expire, and locks that coordinate nothing across servers)**

## Why It Matters

- **Read-through**: `cache::remember(key, ttl, async || ..)` returns the cached value or computes and stores it. "If several concurrent requests miss the cache at the same time, each runs the closure"; `cache::flexible` serves a stale value while one background refresh runs, but a cold or fully expired key still runs the closure for each request, so guard expensive cold values with a lock
- **Locks release themselves only with `get`**: "Locks acquired via `acquire` or by awaiting `block` must be released explicitly with `release`. Dropping a lock or panicking does not release it, so it remains held until its duration expires." and "Using `get` releases the lock automatically, even if the request is cancelled." An early `?` between `acquire` and `release` holds the lock until its TTL ends
- **Shared store**: "Locks on the `memory` store only coordinate within a single process, and the `discard` store does not enforce locks." With more than one process (web plus workers, or several servers), use `database` or `redis` for locks, the scheduler, unique jobs and `queue:restart`
- **Transactions**: "acquire the lock before starting the transaction"
- **Flushing**: "Flushing ignores `CACHE_PREFIX`", and flushing the Redis store deletes the whole Redis database. Forget keys instead
- **Keys**: no secrets in keys (they appear in logs and traces); namespace them, such as `users:{id}:stats`

## Incorrect

```rust
use laravel::cache;
use laravel::prelude::*;

async fn send_invoices() -> laravel::Result<()> {
    Ok(())
}

// ❌ acquire then ?: an error from send_invoices returns before release, and the lock stays held for 2 minutes
pub async fn run_invoices() -> laravel::Result<()> {
    let lock = cache::lock("invoices", 2.minutes())?;

    if lock.acquire().await? {
        send_invoices().await?;
        lock.release().await?;
    }

    Ok(())
}
```

## Correct

```rust
use laravel::cache;
use laravel::prelude::*;

use crate::models::User;

async fn send_invoices() -> laravel::Result<()> {
    Ok(())
}

// ✅ get releases the lock when the closure returns Ok or Err, and in the background if the
// caller is cancelled; None means another process holds it
pub async fn run_invoices() -> laravel::Result<()> {
    let sent: Option<()> = cache::lock("invoices", 2.minutes())?.get(async || send_invoices().await).await?;

    if sent.is_none() {
        tracing::info!("invoices already running elsewhere");
    }

    Ok(())
}

// ✅ Read-through cache with a span TTL
pub async fn user_count() -> laravel::Result<u64> {
    cache::remember("users:count", 10.minutes(), async || User::query().count().await).await
}
```

## Why

- **Locks are released when the work ends**, on success or error, without a `release` call to forget. If the release itself cannot run (the store is down, or the app is shutting down when a cancelled caller's background release would start), the lock frees at its TTL, as it does when the work runs longer than the TTL, so size the TTL to the work
- **Coordination is real** across every process that shares the store

Reference: `<docs>/cache.md` (Retrieve and store, Stale while revalidate, Atomic locks, Removing items) · `<docs>/scheduling.md` (Preventing overlap) · Internal: `jobs-thin-schedule`, `ops-cargo-features-and-drivers`
