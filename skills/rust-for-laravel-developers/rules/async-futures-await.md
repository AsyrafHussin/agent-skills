---
title: Await Every Future, and Never Block Inside async Code
impact: HIGH
impactDescription: Avoids work that silently never runs, and one slow call stalling every request on the thread
tags: rust, php, laravel, async, await, futures, blocking, tokio
---

## Await Every Future, and Never Block Inside async Code

**Impact: HIGH (Avoids work that silently never runs, and one slow call stalling every request on the thread)**

## In PHP

```php
$response = Http::get($url);   // the call runs here, and the line waits
sleep(1);                       // pauses this request only
```

PHP code is synchronous: each request has its own process or worker, so a slow call only slows that request.

## What Changes

- **An `async fn` call returns a future that does nothing yet**: "futures in Rust are lazy: they don't do anything until you ask them to with the `await` keyword." Forgetting `.await` means the work never happens; the compiler warns "futures do nothing unless you `.await` or poll them", and `let _ = ..` silences that warning without running anything
- **A runtime drives futures**: "Most languages that support async bundle a runtime, but Rust does not." A web framework (Laravel for Rust uses Tokio) provides it; your handlers are `async fn`
- **Many requests share a few threads**: "Everything between await points is synchronous ... that future will block any other futures from making progress." So `std::thread::sleep`, `std::fs`, and CPU-heavy work inside an `async fn` stall other requests. Use the async versions (`tokio::time::sleep`, which needs Tokio's `time` feature; `tokio::fs`) or move the work to a blocking thread (`tokio::task::spawn_blocking`, or `laravel::task::spawn_blocking` in Laravel for Rust)
- **Concurrency is explicit**: two awaited calls in a row run one after the other; to run them together, join them (`tokio::join!`, or `laravel::task::try_join!`). Laravel for Rust's `laravel::task` also has `map` (a list of items with a concurrency limit), `timeout` and `select!`
- **A spawned task is not a queue job**: `tokio::spawn` starts the work without `.await`, and dropping its `JoinHandle` detaches it, but the task lives only in this process: a restart or deploy can drop it unfinished, and nothing retries it. Work that must happen (a receipt, a webhook) goes on a queue, as in Laravel PHP (`laravel-php-to-rust`, rule `async-jobs-and-queues`)

## Incorrect

```rust
use std::time::Duration;

async fn send_receipt(order_id: i64) -> String {
    format!("receipt {order_id}")
}

// ❌ The receipt future is created and dropped; and the sleep blocks the runtime thread
pub async fn finish_order(order_id: i64) {
    send_receipt(order_id);
    std::thread::sleep(Duration::from_millis(50));
}
```

## Correct

```rust
use std::time::Duration;

async fn send_receipt(order_id: i64) -> String {
    format!("receipt {order_id}")
}

async fn update_stock(order_id: i64) -> i64 {
    order_id
}

// ✅ Await the work; wait without blocking; run independent calls together
pub async fn finish_order(order_id: i64) -> (String, i64) {
    tokio::time::sleep(Duration::from_millis(50)).await;

    tokio::join!(send_receipt(order_id), update_stock(order_id))
}
```

## Why

- **Work that is written runs**: every future is awaited, deliberately spawned, or queued when it must survive a restart
- **One slow request stays one slow request**: blocking work moves off the threads that serve everyone

Reference: The Rust Programming Language, chapter 17 (Async and Await) · std `Future` · Tokio docs (`time::sleep`, `join!`, `spawn_blocking`) · Internal: `async-shared-state`, `mind-long-running-process`
