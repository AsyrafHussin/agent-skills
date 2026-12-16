---
title: Test Background Work Through Its Function, Not After the Request
impact: MEDIUM
impactDescription: Prevents flaky tests that race task::background, and tests that pass because the work had not run yet
tags: laravel-rust, testing, background, tasks, flaky-tests
---

## Test Background Work Through Its Function, Not After the Request

**Impact: MEDIUM (Prevents flaky tests that race task::background, and tests that pass because the work had not run yet)**

## Why It Matters

- **The request does not wait for it**: `task::background` starts its work at once, while the handler returns its response, and tests do not wait for it either ("Tests do not wait for a command's background work"). `event::dispatch_background` and `mail::send_background` also run in the background, but inside a database transaction they start only when it commits (a rollback discards them), and `send_background` builds and renders the email before it returns
- **Fakes record at once**: with `event::fake()` or `mail::fake()` active, `dispatch_background` and `send_background` record the event or email when they start, instead of running listeners or delivering. Outside a database transaction that is at once, so those fake assertions can run right after the request; inside one the fake records only when it commits, and a rollback records nothing. Only the real listeners and the real delivery race the test
- **What goes wrong**: asserting the side effect right after the request fails (the work has not run) or passes by luck; adding a sleep makes the test slow and still flaky; and a negative assertion ("nothing was written") passes because the work has not happened yet
- **Transactions**: background work runs outside the caller's database transaction, so in production it cannot see rows that transaction has not committed. A test does not show this: with `refresh_database()`, the test's own transaction holds the connection, and a background task found a user the test had created and never committed. Test the commit order separately, not through the background task
- **The fix**: put the work in a named function and test it directly. That test covers the work, not whether the handler starts it; when starting it is part of the contract, test that at the boundary (or queue the work and assert the dispatch). If the work must happen reliably, it belongs on the queue (`run-background-vs-queue` in `laravel-rust-best-practices`), where `queue::fake()` asserts the dispatch
- **Tested on laravel-rust 0.4.0**: right after a request that started a background task, its cache write was missing; it appeared after a short wait. A background task started in a test found a user the test had created, on PostgreSQL 18

## Incorrect

```rust
use app::models::{Order, User};
use laravel::cache;
use laravel::testing::prelude::*;

// ❌ Races the background task: usually None right after the request
#[laravel::test]
async fn shipping_warms_the_recent_orders_cache(app: Application) -> laravel::Result<()> {
    let customer = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &customer).create().await?;

    app.post(format!("/orders/{}/ship", order.id)).acting_as(&customer).await.assert_redirect();

    assert_eq!(cache::get::<bool>(&format!("recent-order:{}", order.id)).await?, Some(true));

    Ok(())
}
```

## Correct

```rust
use laravel::cache;
use laravel::prelude::*;

pub async fn remember_recent_order(order_id: i64) -> laravel::Result<()> {
    cache::put(&format!("recent-order:{order_id}"), true, 1.minutes()).await
}

// ✅ The background work is a function; the test calls it directly
#[laravel::test]
async fn recent_orders_are_remembered(_app: Application) -> laravel::Result<()> {
    remember_recent_order(7).await?;

    assert_eq!(cache::get::<bool>("recent-order:7").await?, Some(true));

    Ok(())
}
```

In the app, the handler starts it with `task::background(async move { remember_recent_order(id).await })?;`.

## Why

- **No timing in tests**: the function's behaviour is checked directly
- **No false passes** from work that had not run yet

Reference: `<docs>/tasks.md` (Background work) · `<docs>/console.md` (Testing commands) · Internal: `bg-commands-ticks-and-schedule`, `fake-queue-vs-sync`
