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
- **What moves**: `laravel::now()`, model timestamps, cache expiry ("Cache expirations follow the application's clock"), rate limits and signed URL expiry
- **What does not**: `SystemTime::now()`, `ZonedDateTime::now()`, `Instant::now()`, and `task::sleep`, which uses real time. Code that reads those cannot be tested with travel; read `laravel::now()` in the app
- **Never sleep to wait for time**: travel instead. A test that sleeps for a TTL is slow and still depends on the machine
- **Side effect**: travelling also expires cache keys the test itself wrote, so read probes before travelling
- **Tested on laravel-rust 0.1.4**: after `travel(11.minutes())` a 10-minute cache key was gone; `laravel::now()` returned the same instant twice after travelling; `SystemTime::now()` did not move; `task::sleep(300.milliseconds())` still took 300 ms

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

// ✅ The job writes its 10-minute marker; the application clock moves past it instantly
#[laravel::test]
async fn the_receipt_marker_expires(app: Application) -> laravel::Result<()> {
    app.job(SendReceipt { order_id: 7 }).await.assert_succeeded();
    assert_eq!(cache::get::<bool>("receipt:7").await?, Some(true));

    app.travel(11.minutes());

    assert_eq!(cache::get::<bool>("receipt:7").await?, None);

    Ok(())
}
```

## Why

- **Fast, deterministic time tests**
- **The app and its tests share one clock**

Reference: `<docs>/testing.md` (Time travel) · `<docs>/time.md` (The current time, Testing) · `<docs>/cache.md` (Testing) · Internal: `bg-workflows`, `bg-commands-ticks-and-schedule`
