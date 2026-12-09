---
title: Run Jobs With app.job and Always Assert How the Attempt Ended
impact: HIGH
impactDescription: Prevents job tests that pass when the job errors, panics, or never runs because its model is missing
tags: laravel-rust, testing, queues, jobs, attempts, failed
---

## Run Jobs With app.job and Always Assert How the Attempt Ended

**Impact: HIGH (Prevents job tests that pass when the job errors, panics, or never runs because its model is missing)**

## Why It Matters

- **`app.job(job)` runs one attempt**: "The job runs through its middleware as it would on a worker. Call `attempt(n)` ..." The job is serialized and deserialized first, so models are read again from the database
- **A failing job does not fail the test**: the source says it plainly: "A job that fails or panics doesn't fail the test, so assert how the job ended on the result." `app.job(X).await;` with no assertion passes, and there is not even a warning. End every call with `assert_succeeded()`, `assert_failed_with::<E>()`, `assert_released_after(..)` or `assert_deleted()`
- **`failed` does not run**: "Test attempts run once without retrying or invoking `failed`." Test the cleanup in `failed` by calling it directly, or through the code it calls
- **Missing models**: when a job's model row is gone, "the worker deletes the job without running it". `assert_deleted()` also matches that case, so it passes when `handle` never ran; assert the job's effect as well
- **Tested on laravel-rust 0.3.0**: `app.job(FailingJob { .. }).await;` passed with no assertion; `failed` did not run under `app.job`; a job whose post had been deleted passed `assert_deleted()` without running `handle`

## Incorrect

```rust
use app::jobs::SendReceipt;
use laravel::testing::prelude::*;

// ❌ Passes whether the job succeeds, returns an error or panics
#[laravel::test]
async fn the_receipt_job_runs(app: Application) {
    app.job(SendReceipt { order_id: 7 }).await;
}
```

## Correct

```rust
use app::jobs::SendReceipt;
use laravel::cache;
use laravel::testing::prelude::*;

// ✅ The attempt's outcome, and the job's effect
#[laravel::test]
async fn the_receipt_job_records_the_receipt(app: Application) -> laravel::Result<()> {
    app.job(SendReceipt { order_id: 7 }).await.assert_succeeded();

    assert_eq!(cache::get::<bool>("receipt:7").await?, Some(true));

    Ok(())
}
```

For a retry policy, run a later attempt: `app.job(job).attempt(3).await.assert_failed_with::<PaymentDeclined>();`.

## Why

- **A broken job fails its test**
- **Each attempt's outcome is explicit**, including releases and deletions

Reference: `<docs>/queues.md` (Testing a job, Models in jobs, Failed jobs) · Internal: `fake-queue-vs-sync`
