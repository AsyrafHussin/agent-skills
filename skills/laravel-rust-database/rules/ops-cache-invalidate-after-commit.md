---
title: Forget Cached Query Results After the Commit, Not Before It
impact: MEDIUM
impactDescription: Narrows the window in which a concurrent read can cache the old value for the whole TTL right after a change
tags: laravel-rust, rust, postgresql, cache, invalidation, after-commit, transactions
---

## Forget Cached Query Results After the Commit, Not Before It

**Impact: MEDIUM (Narrows the window in which a concurrent read can cache the old value for the whole TTL right after a change)**

## Why It Matters

- **Cache the expensive reads**: `cache::remember(key, ttl, async || ..)` "returns the cached value if present, or runs your closure and stores the returned value for the given duration" (`ops-cache-and-locks` in `laravel-rust-best-practices` covers stampedes and locks). Cache data whose visibility never changes, such as a public product name. Data whose visibility or ownership can change is read on the writer with the check in the same query, not cached (`ops-read-replicas`)
- **The race**: if the key is forgotten before the new value is committed, a request that misses the cache in between reads the old row from the database and caches it again. The change commits, and the cache serves the old value until the TTL ends
- **Forget after the commit**: `db::after_commit` runs its callback once the outermost transaction commits ("If the transaction rolls back, Laravel discards it"), so a miss after the forget that reads from the writer gets the committed value (the Correct `cached_product_name` reads with `use_write_connection()`; a replica may still return the old row). "When no transaction is active, the callback runs immediately". If the callback fails, the data stays committed and `db::transaction` returns an `AfterCommitError` (`data-transactions` in `laravel-rust-best-practices`); the old entry then stays until its TTL
- **What it does not close**: `remember` reads, runs the closure, then stores. A request that misses the cache, reads the old row before the commit, and stores it after the forget still caches the old value for the whole TTL. Reads routed to a lagging replica can do the same (`ops-read-replicas`). Where a stale value matters, keep the TTL short or skip the cache
- **Which stores this concerns**: a `database` cache store on the same connection joins the transaction ("cache writes participate in the transaction and roll back if the transaction fails"); the `memory` store does not, and neither does a store on another connection or service. The `memory` store is also per process: a forget in one process leaves the entry in every other process, so share a `database` or `redis` store when more than one process caches
- **Tested on laravel-rust 0.3.0 on PostgreSQL 18** (`memory` cache store): while another transaction held the product's row so the update waited, a `cached_product_name` call returned and cached the old name. With the Incorrect `rename_product`, `cached_product_name` still returned the old name after the update committed; with the Correct one it returned the new name.

## Incorrect

```rust
use laravel::cache;
use laravel::db;
use laravel::model::update;
use laravel::prelude::*;

use crate::models::Product;

// Product names in this app are public and never hidden, so a cached name needs no per-user check
pub async fn cached_product_name(product_id: i64) -> laravel::Result<String> {
    cache::remember(&format!("products:{product_id}:name"), 10.minutes(), async || {
        Ok(Product::query().filter(Product::id.eq(product_id)).use_write_connection().first_or_fail().await?.name)
    })
    .await
}

// ❌ Forgets first: a read between the forget and the commit caches the old name for 10 minutes.
// Called from an admin-only handler.
pub async fn rename_product(product_id: i64, name: &str) -> laravel::Result<()> {
    cache::forget(&format!("products:{product_id}:name")).await?;

    db::transaction(async |_| {
        let mut product = Product::find_or_fail(product_id).await?;

        update!(product { name: name }).await?;

        Ok(())
    })
    .await
}
```

## Correct

```rust
use laravel::cache;
use laravel::db;
use laravel::model::update;
use laravel::prelude::*;

use crate::models::Product;

// Product names in this app are public and never hidden, so a cached name needs no per-user check
pub async fn cached_product_name(product_id: i64) -> laravel::Result<String> {
    cache::remember(&format!("products:{product_id}:name"), 10.minutes(), async || {
        Ok(Product::query().filter(Product::id.eq(product_id)).use_write_connection().first_or_fail().await?.name)
    })
    .await
}

// ✅ The key is forgotten once the new name is committed. Called from an admin-only handler.
pub async fn rename_product(product_id: i64, name: &str) -> laravel::Result<()> {
    db::transaction(async |_| {
        let mut product = Product::find_or_fail(product_id).await?;

        update!(product { name: name }).await?;

        db::after_commit(async move || {
            cache::forget(&format!("products:{product_id}:name")).await?;

            Ok(())
        })
        .await
    })
    .await
}
```

## Why

- **The common case is covered**: a writer read that misses between the forget and the commit no longer re-caches the old value. Still open: a read that started before the commit and stores after the forget, a callback lost because the process stopped first ("After-commit callbacks are held in memory, so they are lost if the process stops before they run"), and a failed callback; the TTL bounds all three
- **Rolled-back changes keep their cache**, since the callback is discarded with them

Reference: `<docs>/cache.md` (Configuration, Retrieve and store, Removing items, The database store) · `<docs>/database.md` (After-commit work) · Internal: `ops-read-replicas`, `laravel-rust-best-practices`
