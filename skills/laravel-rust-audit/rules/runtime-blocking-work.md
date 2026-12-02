---
title: Keep Blocking Work Off the Async Runtime
impact: MEDIUM
impactDescription: Stops one slow request or job from stalling every other request on the same thread
tags: laravel-rust, audit, async, tokio, performance, spawn-blocking
---

## Keep Blocking Work Off the Async Runtime

**Impact: MEDIUM (Stops one slow request or job from stalling every other request on the same thread)**

## Why It Matters

- **Risk**: Laravel for Rust runs on Tokio, where "a handful of threads can serve thousands of concurrent requests" (installation guide). The docs warn that CPU-heavy work or synchronous libraries "block their OS thread until finished, delaying other requests sharing that thread". In jobs, a timeout cancels a job only at its next `.await`, so blocking code also outlives its timeout
- **Impact**: Latency spikes for unrelated users, and a few concurrent slow requests can make the app look down
- **How to find it**: Grep handlers, jobs and listeners for `std::fs::`, `std::thread::sleep`, `std::net::`, blocking HTTP clients, and CPU-heavy work (image resizing, large CSV or PDF builds). Database queries and Laravel's HTTP client are already async

## Incorrect

```rust
use laravel::prelude::*;

#[laravel::query]
pub struct ReportQuery {
    #[default]
    pub year: String,
}

pub async fn report(Query(query): Query<ReportQuery>) -> String {
    let year: i32 = query.year.parse().unwrap();
    // ❌ Synchronous file read and sleep on a runtime thread
    let template = std::fs::read_to_string("storage/app/report.txt").unwrap_or_default();
    std::thread::sleep(std::time::Duration::from_millis(50));

    format!("{template}{year}")
}
```

## Correct

```rust
use laravel::prelude::*;
use laravel::task;

#[laravel::query]
pub struct ReportQuery {
    #[default = 2026]
    #[validate(min_value(2000), max_value(2100))]
    pub year: i32,
}

pub async fn report(Query(query): Query<ReportQuery>) -> laravel::Result<String> {
    // ✅ Async file read; CPU work on the blocking pool
    let template = tokio::fs::read_to_string("storage/app/report.txt").await.unwrap_or_default();
    let body = task::spawn_blocking(move || format!("{template}{}", query.year)).await?;

    Ok(body)
}
```

`tokio::fs` needs the `fs` feature on `tokio`, which new apps enable in `Cargo.toml`. To wait without blocking, use `laravel::task::sleep(500.milliseconds()).await` in handlers and jobs, and `run.sleep(..)` in a workflow's `handle`.

## Why

- **Other requests keep moving**: `task::spawn_blocking` "runs the closure on a dedicated blocking thread pool while preserving your application context and tracing span"
- **Severity**: Grade by reach and by what you observed. A blocking call that any visitor can trigger, and that measurably delays other requests, is Medium; one that only admins reach is usually Low

Reference: `<docs>/installation.md` · `<docs>/tasks.md` (Blocking work) · `<docs>/queues.md` (Retries and timeouts) · Internal: `runtime-panics-and-ignored-results`, `background-workflow-replay`
