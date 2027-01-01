---
title: Move the Application Clock With travel, Never Sleep, and Know What It Moves
impact: MEDIUM
impactDescription: Avoids slow sleeping tests, expiry tests that cannot pass, and probes that vanish when the clock moves
tags: laravel-rust, testing, time, travel, freeze-time, cache
---

## Move the Application Clock With travel, Never Sleep, and Know What It Moves

**Impact: MEDIUM (Avoids slow sleeping tests, expiry tests that cannot pass, and probes that vanish when the clock moves)**

## Why It Matters

- **The tools**: `app.travel(31.days())`, `app.travel_to(timestamp)`, `app.freeze_time()`, `app.freeze_second()` ("so a time your test compares with one the database stored to the second matches exactly") and `app.travel_back()`. "After it travels, the application's time stands still until you call `travel_back`"
- **What moves**: `laravel::now()`, model timestamps, cache expiry in the `memory` store tests use ("Cache expirations follow the application's clock"), rate limits and signed URL expiry. A Redis cache expires keys on the Redis server's own clock, so travel does not expire them
- **What does not**: `SystemTime::now()`, `ZonedDateTime::now()`, `Instant::now()`, and `task::sleep`, which uses real time unless the test calls `task::fake_sleep()` (since 0.6.0: every `task::sleep` returns at once and is recorded in `sleeps.slept()`; chain `.and_travel()` to move the clock by each sleep). Code that reads those cannot be tested with travel; read `laravel::now()` in the app
- **Never sleep to wait for time**: travel instead. A test that sleeps for a TTL is slow and still depends on the machine
- **Side effect**: travelling also expires cache keys the test itself wrote, so read probes before travelling
- **Check both sides of a lifetime**: present a second before it ends and gone exactly when it ends (the `memory` store treats a key as expired at its expiry instant), with the clock frozen before the value is written; a check at the start and one well past the end also passes for a much shorter lifetime
- **Tested on laravel-rust 0.7.0**: with the clock frozen, a 10-minute cache key was present after `travel(599.seconds())` and gone after a further `travel(1.seconds())`, at exactly 10 minutes, while a key written with a 601-second lifetime was still present there; `laravel::now()` returned the same instant twice after travelling; `SystemTime::now()` did not move; `task::sleep(300.milliseconds())` still took 300 ms; with `task::fake_sleep()` a 5-second `task::sleep` returned at once, was recorded and left the clock alone, and with `.and_travel()` a 5-minute sleep moved `laravel::now()` 5 minutes

## Incorrect

```rust
use app::jobs::SendReceipt;
use laravel::cache;
use laravel::testing::prelude::*;

// ❌ Sleeps through real time to wait out the receipt's 10-minute cache entry: far too slow to run
#[laravel::test]
async fn the_receipt_marker_expires(app: Application) -> laravel::Result<()> {
    app.job(SendReceipt { order_id: 7 }).await.assert_succeeded();

    laravel::task::sleep(601.seconds()).await;

    assert_eq!(cache::get::<bool>("receipt:7").await?, None);

    Ok(())
}
```

## Correct

```rust
use app::jobs::SendReceipt;
use laravel::cache;
use laravel::testing::prelude::*;

// ✅ The clock is frozen before the job writes its 10-minute marker, then moved to a second
// before the 10 minutes and to exactly 10 minutes: a lifetime a second shorter or longer fails
#[laravel::test]
async fn the_receipt_marker_expires(app: Application) -> laravel::Result<()> {
    app.freeze_time();
    app.job(SendReceipt { order_id: 7 }).await.assert_succeeded();

    app.travel(599.seconds());
    assert_eq!(cache::get::<bool>("receipt:7").await?, Some(true));

    app.travel(1.seconds());
    assert_eq!(cache::get::<bool>("receipt:7").await?, None);

    Ok(())
}
```

## Why

- **Fast, deterministic time tests**
- **The app and its tests share one clock**

Reference: `<docs>/testing.md` (Time travel) · `<docs>/time.md` (The current time, Testing) · `<docs>/cache.md` (Testing) · Internal: `bg-workflows`, `bg-commands-ticks-and-schedule`
