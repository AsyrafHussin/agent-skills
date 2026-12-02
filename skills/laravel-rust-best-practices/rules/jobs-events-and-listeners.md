---
title: Queue Slow Listeners, and Know That Listener Errors Fail the Dispatch
impact: MEDIUM
impactDescription: Prevents slow side effects blocking responses, one failing listener failing the request, and listeners that run twice
tags: laravel-rust, rust, events, listeners, queues, transactions
---

## Queue Slow Listeners, and Know That Listener Errors Fail the Dispatch

**Impact: MEDIUM (Prevents slow side effects blocking responses, one failing listener failing the request, and listeners that run twice)**

## Why It Matters

- **Listeners run inline by default**: "`dispatch` invokes the event's listeners sequentially and resolves once all of them finish." A listener that sends mail or calls an API makes the request wait for it
- **One error stops the rest**: "If a listener returns an error, any remaining listeners are skipped and `dispatch` returns that error." With `?` in a handler, the user gets an error response for a failed side effect. Report instead when the side effect is optional: `if let Err(error) = event.dispatch().await { laravel::report(error); }`
- **Queue the slow ones**: `#[listener(queued)]` pushes a job; "the event must also derive `Queueable`", and job options such as `tries` apply
- **Transactions**: events "dispatched inside a database transaction wait until the outermost transaction commits ... If the transaction rolls back, the pending events are discarded". `#[listener(at_dispatch)]` runs inside the transaction instead; keep those fast
- **Register once**: a `#[listener]` function is discovered automatically. "Do not also pass a `#[listener]` function to `events.listen`, or it will run twice"
- **Testing**: `event::fake()` stops listeners from running; to test a queued listener, use `queue::fake()` alone, since with both fakes "nothing reaches the queue"

## Incorrect

```rust
use laravel::event::{Event, listener};

#[derive(Event)]
pub struct PostPublished {
    pub post_id: i64,
}

// ❌ A slow external call inline: the publishing request waits for it, and fails if it fails
#[listener]
pub async fn notify_search_engine(event: Event<PostPublished>) -> laravel::Result<()> {
    laravel::http::client::post("https://search.example.com/ping")
        .json(&serde_json::json!({ "post": event.post_id }))
        .ensure_successful()
        .await?;

    Ok(())
}
```

## Correct

```rust
use laravel::event::{Event, listener};
use laravel::queue::Queueable;

#[derive(Event, Queueable)]
pub struct PostPublished {
    pub post_id: i64,
}

// ✅ Queued (on a durable driver with a worker): the request does not wait, and a failure is retried, not shown to the user
#[listener(queued, tries = 3)]
pub async fn notify_search_engine(event: Event<PostPublished>) -> laravel::Result<()> {
    laravel::http::client::post("https://search.example.com/ping")
        .json(&serde_json::json!({ "post": event.post_id }))
        .ensure_successful()
        .await?;

    Ok(())
}
```

## Why

- **Fast responses**: side effects run on the queue
- **Failures are contained** and retried, instead of failing the action that caused them

Reference: `<docs>/events.md` (Dispatching events, Failures, Queued listeners, Database transactions, Testing) · Internal: `data-transactions`, `run-http-client`
