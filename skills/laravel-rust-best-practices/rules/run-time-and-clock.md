---
title: Read Time From laravel::now(), Store UTC, and Convert Only to Display
impact: MEDIUM
impactDescription: Keeps time-based logic testable with app.travel, and avoids off-by-a-day bugs around midnight
tags: laravel-rust, rust, time, timezones, testing, travel, utc
---

## Read Time From laravel::now(), Store UTC, and Convert Only to Display

**Impact: MEDIUM (Keeps time-based logic testable with app.travel, and avoids off-by-a-day bugs around midnight)**

## Why It Matters

- **One clock**: "Always read the time with `laravel::now()`, not Jiff's `ZonedDateTime::now()` or the standard library's `SystemTime::now()`, so your tests can move the clock." `app.travel(..)`, `travel_to` and `freeze_time` move the application clock (`laravel::now()`, cache expiry, signed URL expiry), not `SystemTime::now()` or `ZonedDateTime::now()`
- **UTC everywhere**: "Laravel has no application-wide timezone setting. Its clock, time travel in tests, and scheduled tasks all use UTC." Store `Timestamp`s as they are; convert with `in_tz(..)` only for display
- **Durations**: "Whenever a Laravel API accepts a duration, such as a cache TTL or a job delay, pass a span like `10.minutes()`"
- **Day boundaries**: `is_today()` on a UTC timestamp is wrong for a user in Chicago shortly after midnight UTC; convert to the user's zone before comparing dates
- **Workflows**: "Read the current time and random values inside steps", so replays see the recorded value
- **Tested on laravel-rust 0.1.4**: after `app.travel(31.days())`, the `laravel::now()` version of the trial check returned expired and the `SystemTime` version did not

## Incorrect

```rust
use std::time::{Duration, SystemTime};

// ❌ The system clock: app.travel cannot move it, so a test for the 30-day trial cannot pass
pub fn trial_expired(created_at: SystemTime) -> bool {
    SystemTime::now().duration_since(created_at).unwrap_or_default() > Duration::from_secs(30 * 24 * 3600)
}
```

## Correct

```rust
use laravel::prelude::*;
use laravel::time::Timestamp;

// ✅ The application clock and a span: a test moves time with app.travel(31.days())
pub fn trial_expired(created_at: &Timestamp) -> bool {
    created_at.plus(30.days()).is_past()
}

// ✅ UTC stored, converted only to show it
pub fn local_label(at: &Timestamp, zone: &str) -> laravel::Result<String> {
    Ok(at.in_tz(zone)?.format("%Y-%m-%d %H:%M"))
}
```

## Why

- **Tests control time**, so expiry, trial and TTL logic is actually tested
- **No double conversions**: one stored form, converted at the edge

Reference: `<docs>/time.md` (The current time, Timezones, Lengths of time, Testing) · `<docs>/testing.md` (Time travel) · `<docs>/workflows.md` · Internal: `jobs-thin-schedule`
