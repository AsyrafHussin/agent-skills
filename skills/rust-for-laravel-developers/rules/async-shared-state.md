---
title: Share State With Arc, Atomics and the Right Mutex
impact: HIGH
impactDescription: Avoids data races the compiler rejects, deadlocks, and std Mutex guards held across await
tags: rust, php, laravel, arc, mutex, atomics, send, sync, concurrency
---

## Share State With Arc, Atomics and the Right Mutex

**Impact: HIGH (Avoids data races the compiler rejects, deadlocks, and std Mutex guards held across await)**

## In PHP

```php
Cache::increment('page_views');                         // shared state lives outside PHP
Cache::lock('report', 10)->get(fn () => buildReport());
```

Under PHP-FPM, each request starts with fresh memory, so shared state goes through Redis, the database or the cache.

## What Changes

- **Memory can be shared**: a Rust server shares memory between requests and threads, so the compiler checks how. `Send`: a value's "ownership ... can be transferred between threads"; `Sync`: it is "safe ... to be referenced from multiple threads"
- **The tools**:

| Need | Rust |
|---|---|
| Share read-only data between tasks | `Arc<T>` ("like `Rc<T>` ... safe to use in concurrent situations") |
| A shared counter | `AtomicU64` (no lock) |
| A shared value that changes | `Arc<Mutex<T>>` or `Arc<RwLock<T>>` |
| Single-threaded sharing | `Rc<T>` and `RefCell<T>` ("only for use in single-threaded scenarios") |

- **Do not hold a std `Mutex` guard across `.await`**: clippy's `await_holding_lock` (warn by default) flags it, because the std mutex is "not designed to operate in an async context across await points". Drop the guard before awaiting, or use `tokio::sync::Mutex` when the lock must be held across an await
- **Shared state is still per process**: two servers or a web process and a queue worker do not share memory. State every instance must see still belongs in the database, Redis or a shared cache, as in PHP
- **`Arc<Mutex<T>>` everywhere is the clone-everything of concurrency**: keep shared state small, and prefer passing owned data

## Incorrect

```rust
use std::sync::{Arc, Mutex};

async fn fetch_price(_id: i64) -> i64 {
    1250
}

// ❌ The std Mutex guard is held while awaiting: clippy::await_holding_lock
pub async fn refresh(prices: Arc<Mutex<Vec<i64>>>, id: i64) {
    let mut guard = prices.lock().expect("prices lock");
    let price = fetch_price(id).await;
    guard.push(price);
}
```

## Correct

```rust
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};

async fn fetch_price(_id: i64) -> i64 {
    1250
}

// ✅ Await first, then lock briefly
pub async fn refresh(prices: Arc<Mutex<Vec<i64>>>, id: i64) {
    let price = fetch_price(id).await;

    prices.lock().expect("prices lock").push(price);
}

// ✅ A counter needs no lock
pub fn record_view(views: &AtomicU64) -> u64 {
    views.fetch_add(1, Ordering::Relaxed).wrapping_add(1)
}
```

## Why

- **No data races**: the compiler refuses to share non-`Sync` data between threads
- **No stalled runtime**: a lock held across an await can block other tasks that need it

Reference: The Rust Programming Language, chapters 15.4 (Rc), 15.5 (RefCell), 16.3 (Shared-State Concurrency), 16.4 (Send and Sync) · Clippy `await_holding_lock` · Internal: `mind-long-running-process`, `async-futures-await`
