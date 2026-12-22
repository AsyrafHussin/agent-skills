---
title: Fake the Queue to Test Dispatching; Know What the Sync Queue Hides
impact: HIGH
impactDescription: Avoids tests where delayed jobs run at once, retries never happen, and a failing job turns a working request into a 500
tags: laravel-rust, testing, queues, sync, fakes, jobs
---

## Fake the Queue to Test Dispatching; Know What the Sync Queue Hides

**Impact: HIGH (Avoids tests where delayed jobs run at once, retries never happen, and a failing job turns a working request into a 500)**

## Why It Matters

- **Tests use the sync queue**: "In tests, Laravel routes all jobs to the `sync` connection by default, even when a job, chain, batch, or queued notification specifies another connection. Unless you fake the queue, dispatched jobs execute immediately"
- **What sync hides**: a `.delay(10.minutes())` job runs during the request; a job that releases itself runs once and is never retried; "it does not debounce dispatches"; and a job that fails runs its `failed` hook during the request and, when the handler returns the dispatch's error (`.await?`), turns the request into an error response: a `500`, or the status the job's error carries (a `409` for a `#[status(409)]` error). In production the request succeeds once the job is queued, and the worker retries the job only if its `tries` (or its `retry_for` window, which replaces `tries`) allows it ("By default, a job that returns an error or panics is attempted once and not retried")
- **Test the dispatch with the fake**: `queue::fake()` records jobs instead of running them, "round-trips each job through serialization so serialization bugs fail your test immediately", and "respects database transactions and records jobs only after commit". Assert the job, its data and its delay with `assert_pushed_where`, and how many times it was pushed with `assert_pushed_times::<T>(n)` (`assert_pushed_where` also passes when the job is pushed twice)
- **The fake records `dispatch_sync` too**: under `queue::fake()`, `job.dispatch_sync()` is recorded and `handle` does not run
- **Unique jobs**: "The fake tracks unique jobs without taking locks in your application's cache", so a second dispatch of a `#[job(unique)]` job with the same `unique_id` is not recorded, and `assert_pushed_times::<T>(1)` checks that the duplicate was ignored. Since 0.5.0, awaiting a dispatch returns `Option<JobId>` (`queue::bulk` gives `Vec<Option<JobId>>`, `queue::chain` gives `Option<ChainDispatched>`): `None` "when a unique job already holds its lock", so a test can also assert that the second dispatch returned `None`. On `sync`, two dispatches awaited one after the other both run and both return `Some`, because the first releases its lock before the second starts; a dispatch that overlaps one still holding the lock is ignored and returns `None`
- **Batches**: `assert_batched_job_where::<T>(..)` and `assert_batched_job_times::<T>(n)` check the jobs inside dispatched batches, chains included; `assert_pushed` does not see them
- **Queued mail is a job too**: with `queue::fake()` alone, `mail::to(..).queue(..)` is recorded on the queue fake, so `assert_nothing_pushed()` fails in a handler that queues mail
- **Test the job separately** with `app.job(..)` (`bg-assert-job-outcomes`)
- **Tested on laravel-rust 0.5.0**: without a fake, a job dispatched with a 10-minute delay ran during the request; a `tries = 3` job that released itself ran once; a failing job made the request return `500`, and one failing with a `#[status(409)]` error made it return `409`. With the fake, a `#[job(unique)]` job dispatched twice with the same `unique_id` was recorded once, the first dispatch returning `Some` and the second `None`; without it, two dispatches awaited one after the other both ran and both returned `Some`, while of two overlapping dispatches one ran and the other returned `None`; two jobs in a `queue::batch` passed `assert_batched_job_times(2)` while `assert_not_pushed` also passed for that job type

## Incorrect

```rust
use app::models::{Order, User};
use laravel::testing::prelude::*;

// ❌ The receipt job runs inline on sync: its delay is ignored, and if it fails the request is a 500
#[laravel::test]
async fn shipping_sends_a_receipt_later(app: Application) -> laravel::Result<()> {
    let customer = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &customer).create().await?;

    app.post(format!("/orders/{}/ship", order.id)).acting_as(&customer).await.assert_redirect();

    Ok(())
}
```

## Correct

```rust
use app::jobs::SendReceipt;
use app::models::{Order, User};
use laravel::queue;
use laravel::testing::prelude::*;

// ✅ The dispatch, its data and its delay, without running the job
#[laravel::test]
async fn shipping_queues_a_receipt_for_later(app: Application) -> laravel::Result<()> {
    let customer = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &customer).create().await?;

    let queue = queue::fake();

    app.post(format!("/orders/{}/ship", order.id)).acting_as(&customer).await.assert_redirect();

    queue.assert_pushed_where::<SendReceipt>(|job| job.order_id == order.id && job.delay() == 10.minutes());
    queue.assert_pushed_times::<SendReceipt>(1);

    Ok(())
}
```

## Why

- **The test checks the contract between the request and the worker**: what is queued, with what data, and when
- **No false 500s or false passes** from running jobs inline

Reference: `<docs>/queues.md` (Testing, Faking the queue) · `<docs>/testing.md` (Fakes) · Internal: `fake-bind-before-use`, `bg-assert-job-outcomes`
