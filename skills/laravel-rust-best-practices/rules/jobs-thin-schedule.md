---
title: Keep Scheduled Tasks Thin, Named and Protected From Overlap
impact: MEDIUM
impactDescription: Prevents scheduled work lost on deploys, untestable inline closures, and tasks that run twice at once
tags: laravel-rust, rust, scheduling, cron, without-overlapping, jobs
---

## Keep Scheduled Tasks Thin, Named and Protected From Overlap

**Impact: MEDIUM (Prevents scheduled work lost on deploys, untestable inline closures, and tasks that run twice at once)**

## Why It Matters

- **Point at a job or a function**: "Because callbacks run inside the `schedule:run` process, a deploy or crash can interrupt long-running work. For tasks that take more than a few seconds, schedule a queued job with `job`." Short work calls a named `pub async fn`, which a test can call directly
- **Overlap**: "By default, scheduled tasks run even if the previous instance is still executing." Use `without_overlapping_for(..)`; a callback that uses it "must specify a `name`". On several servers, add `on_one_runner()`
- **Locks need a shared cache**: "the default `memory` store is local to a single process and cannot coordinate across invocations", so `without_overlapping` on `memory` prevents nothing across minutes. Use `schedule.use_cache("database")` or Redis
- **UTC**: "all frequencies are evaluated in UTC"
- **One cron line**: `* * * * * cd /path/to/your-app && ./your-app schedule:run >> /dev/null 2>&1`. "The scheduler does not backfill missed minutes"

## Incorrect

```rust
use laravel::schedule::{self, Schedule};

use crate::models::Post;

// ❌ Inline work in the scheduler process, no name, and runs overlap if one is slow
#[schedule::tasks]
fn schedule(schedule: &mut Schedule) {
    schedule
        .call(async || {
            let drafts = Post::query().filter(Post::published_at.is_null()).get().await?;
            for post in drafts {
                post.delete().await?;
            }

            Ok(())
        })
        .hourly();
}
```

## Correct

```rust
use laravel::prelude::*;
use laravel::queue::{Queueable, job};
use laravel::schedule::{self, Schedule, Weekday};

use crate::models::Post;

#[derive(Queueable)]
pub struct SendWeeklyDigest;

#[job(name = "digests.weekly", tries = 3)]
impl SendWeeklyDigest {
    async fn handle(self) -> laravel::Result<()> {
        Ok(())
    }
}

// ✅ A named function a test can call directly
pub async fn prune_stale_drafts() -> laravel::Result<()> {
    let cutoff = laravel::now().minus(30.days());

    Post::query().filter(Post::published_at.is_null() & Post::created_at.lt(cutoff)).delete().await?;

    Ok(())
}

#[schedule::tasks]
fn schedule(schedule: &mut Schedule) {
    schedule.use_cache("database");

    schedule
        .call(prune_stale_drafts)
        .name("prune-stale-drafts")
        .hourly()
        .without_overlapping_for(30.minutes())
        .on_one_runner();

    // Long work goes to the queue, dispatched by one server only
    schedule.job(SendWeeklyDigest).weekly_on(Weekday::Monday, "08:00").on_one_runner();
}
```

`on_one_runner()` stops a second server dispatching the digest in the same minute; a retried job can still send twice, so make the send itself idempotent (`jobs-payloads-retries-idempotency`). The bulk `delete()` here skips model events (`data-writes-with-fill-structs`); delete model by model if listeners must run.

## Why

- **Testable**: the work is a function with a name, not a closure inside the scheduler
- **No overlapping runs** across processes and servers, as long as each run finishes within the lock's time (`without_overlapping_for`); keep the work bounded

Reference: `<docs>/scheduling.md` (Scheduling queued jobs, Preventing overlap, Running on one runner, Timezones, Running the scheduler) · Internal: `jobs-payloads-retries-idempotency`, `ops-cache-and-locks`
