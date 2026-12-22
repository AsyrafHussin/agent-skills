---
title: Use Background Tasks Only for Best-Effort Work; Queue What Must Happen
impact: HIGH
impactDescription: Prevents receipts, charges and webhooks being lost on a crash or deploy, and tests that race the work they assert
tags: laravel-rust, rust, background, queues, durability, task, jobs
---

## Use Background Tasks Only for Best-Effort Work; Queue What Must Happen

**Impact: HIGH (Prevents receipts, charges and webhooks being lost on a crash or deploy, and tests that race the work they assert)**

## Why It Matters

- **Background is not a queue**: "Background work is not a replacement for a queue. Tasks are not retried on failure and any unfinished work is lost if the process exits unexpectedly. For work that must succeed reliably, such as charging a card or sending a receipt, dispatch a queued job instead"
- **The same holds for** `dispatch_background` events ("kept only in memory and are not retried"), `mail::send_background` ("will not retry or survive a restart"), `db::after_commit` callbacks and `task::spawn`
- **Writing background tasks**: "Capture owned values like IDs with `async move`, and avoid reading the request or session inside the task since it may outlive the HTTP response." Errors the task returns are reported like a handler's ("Laravel reports any errors or panics as it does for handlers"); `task::spawn` errors are not. `task::background(..)` itself returns a `503` error once shutdown has started: propagate it with `?` when the task is the request's main work, but log it when the task is optional and the request has already queued its real work, so a client does not retry (and queue it twice) over a cache warm
- **Queued means durable only on a durable driver**: `database`, `redis` or `sqs` with a running worker. `sync` runs the job inline, and `discard` drops it. Inside a transaction the job is pushed after the commit; if that push fails, `db::transaction` returns the error while the data stays committed ("retry dispatching the job rather than rerunning the transaction"), so work that must eventually happen also needs a record you can reconcile
- **Finish callbacks are not background work**: `context::on_finish(..)` runs cleanup when a request, command or job finishes, even after an error, but "For HTTP requests, finish callbacks run before the response is sent. If you don't want a callback to delay the response, spawn a background task instead." Use it for cleanup such as removing a temporary directory, not to defer work
- **Tests race it**: the handler does not wait for the background work, which may or may not have run when the response arrives, so asserting its side effect right after the request is flaky. Put the work in a named function and test that function, or queue it and assert with `queue::fake()`
- **Tested on laravel-rust 0.5.0**: a request returned its response while the background task it started was still held at a gate, before the task's cache write; the write happened only after the gate opened. A cache write in `context::on_finish` had already happened when the response arrived

## Incorrect

```rust
use laravel::prelude::*;
use laravel::task;

async fn send_receipt(order_id: i64) -> laravel::Result<()> {
    laravel::cache::put(&format!("receipt:{order_id}"), true, 10.minutes()).await
}

// ❌ Called by the checkout handler after it saves the order: the receipt is lost if the
// process restarts before it runs, and never retried on failure
pub async fn order_placed(order_id: i64) -> laravel::Result<()> {
    task::background(async move { send_receipt(order_id).await })?;

    Ok(())
}
```

## Correct

```rust
use laravel::prelude::*;
use laravel::queue::{Queueable, job};
use laravel::task;

#[derive(Queueable)]
pub struct SendReceipt {
    pub order_id: i64,
}

#[job(name = "orders.send-receipt", tries = 5)]
impl SendReceipt {
    async fn handle(self) -> laravel::Result<()> {
        laravel::cache::put(&format!("receipt:{}", self.order_id), true, 10.minutes()).await
    }
}

// ✅ Called by the checkout handler after it saves the order. Must-happen work is queued:
// retried, and visible in failed jobs
pub async fn order_placed(order_id: i64) -> laravel::Result<()> {
    SendReceipt { order_id }.dispatch().await?;

    // Best-effort work, such as warming a cache, may stay in the background; the receipt is
    // already queued, so a background task refused during shutdown is logged, not returned
    if let Err(error) = task::background(async move {
        laravel::cache::put(&format!("recent-order:{order_id}"), true, 1.minutes()).await
    }) {
        tracing::warn!(%error, order_id, "skipped warming the recent-order cache");
    }

    Ok(())
}
```

## Why

- **Important work survives** a deploy or crash, on a durable queue driver with a worker
- **Failures are retried and recorded** instead of disappearing

Reference: `<docs>/tasks.md` (Background work, Spawned tasks) · `<docs>/context.md` (Finish callbacks) · `<docs>/queues.md` (Dispatching jobs, Testing) · `<docs>/events.md` (Background dispatch) · `<docs>/mail.md` · Internal: `jobs-payloads-retries-idempotency`, `data-transactions`
